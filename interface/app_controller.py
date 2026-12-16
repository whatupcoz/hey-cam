import logging
import os
import subprocess
import time
from datetime import date

from PySide6.QtCore import QTimer
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import QMenu, QWidget

from interface.command_actions import execute_timer_command
from core.help_content import build_categories
from interface.help_dialog import HelpDialog
from interface.hey_cam_badge import CARD_H, CARD_W, MARGIN, HeyCamBadge
from interface.group_editor import GroupEditor
from interface.phone_popup import PhoneNotesPopup
from interface.groups_help import GroupsHelpAnchor
from interface.neon import NeonHalo
from interface.vocabulary_help import VocabularyHelpAnchor
from interface.quick_help_card import HelpCard
from interface.screens import classroom_scale, classroom_screen, set_classroom_screen
from interface.tracker_window import TrackerController
from interface.vocabulary_controller import VocabularyController
from interface.class_flow_bar import CORNER_RADIUS
from interface.class_flow_controller import ClassFlowController
from interface.observations_controller import ObservationsController
from interface.hands_up_controller import HandsUpController
from interface.companion_card import CompanionCard
from interface.class_end_dialog import ClassEndDialog
from interface.explorer import show_files
from interface.microphone_widget import MicrophoneWidget
from interface.pill_bar import PillBar
from interface.reward_time_controller import RewardTimeController
from interface.rewards_page import RewardsPage
from interface.teacher_panel import TeacherPanel
from interface.timer_widget import TimerWidget, format_time
from interface.voice_widget import WAKE_PHRASE, VoiceWidget
from core import pill_bar as pb
from core.display_voice import TARGETS, plan_display
from core.help_motion import HelpAnchor
from core.layout import STRIP_HEIGHT
from modules.timer.timer_logic import CountdownTimer

log = logging.getLogger(__name__)

AUTO_REWARD_DELAY_MS = 2500   # tras «Class finished», antes de empezar Reward time


class AppController(QWidget):
    """Coordinador de la app. Ya no es una ventana: nunca se muestra. Crea los
    controladores, la voz, la insignia y el panel del profesor."""

    SWAP_SECONDS = 0.28   # fundido entre la insignia y el timer
    SWAP_FRAME_MS = 16

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self._cleared = False       # pantalla despejada con la voz (clear the screen)
        self._cleared_seen = None
        self.tracker = TrackerController(self)
        self.tracker.on_groups_attention = (
            lambda: self.teacher_panel.show_page("grouping")
        )
        self.vocabulary = VocabularyController(self, self.settings)
        self.classflow = ClassFlowController(self, lambda: self.tracker._ensure_store())
        self.help_card = HelpCard()
        self.reward_time = RewardTimeController(
            self, lambda: self.tracker._ensure_store()
        )
        self.reward_time.on_tickets_changed = self._refresh_leaderboard
        # EXPLORATORIO: notas desde el celular (solo con HEYCAM_COMPANION=1)
        self.observations = ObservationsController(
            self, lambda: self.tracker._ensure_store(), self.classflow
        )
        self.rewards_page = None   # se crea al abrir Rewards por primera vez
        self.hands_up = HandsUpController(
            lambda: self.tracker._ensure_store(), self.settings,
            lambda: self.timer_widget.sound_enabled,
        )

        self.timer_widget = TimerWidget()
        self.timer_widget.finished.connect(self.on_timer_finished)

        self.microphone_widget = MicrophoneWidget()
        self.voice_widget = VoiceWidget(self.microphone_widget, self.timer_widget)
        self.voice_widget.router.register("timer", self.handle_timer_command)
        self.voice_widget.router.register("window", self.handle_window_command)
        self.voice_widget.router.register("tracker", self.tracker.handle_command)
        self.voice_widget.router.register("groups", self.tracker.handle_groups_command)
        self.voice_widget.router.register("vocabulary", self.handle_vocabulary_command)
        self.voice_widget.router.register("classflow", self.classflow.handle_command)
        self.voice_widget.router.register("reward", self.reward_time.handle_command)
        self.voice_widget.router.register("display", self.handle_display_command)
        self.voice_widget.router.register("help", self.handle_help_command)
        self.voice_widget.router.register("hands", self.hands_up.handle_command)
        self.vocabulary.attach_voice(self.voice_widget)
        self.classflow.attach_voice(self.voice_widget)
        # Una clase nueva empieza con la lista de palabras de hoy en cero
        self.classflow.on_start = self._on_class_start
        self.classflow.on_completed = self._on_class_completed
        self.voice_widget.loader.loaded.connect(self.on_voice_model_loaded)

        # El micrófono se guarda en el momento en que el profesor lo elige
        self.microphone_widget.device_combo.activated.connect(
            self.on_microphone_chosen
        )

        self.restore_settings()
        self.tracker.restore(self.settings.get("tracker"))
        self._build_pill_bar()
        # EXPLORATORIO: tarjeta "Phone Notes" en su propia pagina
        self.companion_card = CompanionCard()
        self.companion_card.on_toggled = self._set_companion
        self._wire_objectives(self.teacher_panel.class_page.objectives_card)
        self.classflow.wire_objectives = self._wire_objectives
        self.vocabulary.get_group = self._active_group_name
        self.classflow.on_select_group = self._select_group
        self.classflow.on_new_group = self._new_group
        self.classflow.on_edit_group = self._edit_group
        self.classflow.on_phone = self._open_phone_popup
        self.classflow.phone_status = self.observations.phone_state
        self.classflow.on_objectives = self.observations.objectives_for
        self.companion_card.on_report = self._open_report
        self.observations.on_status = self.companion_card.set_status
        self.teacher_panel.host_phone_notes(self.companion_card)
        self.teacher_panel.host_hands_up(self.hands_up.card)

    def _set_companion(self, on):
        """Enciende o apaga las notas desde el celular (tarjeta Phone Notes)."""
        if on:
            text = self.observations.start()
        else:
            self.observations.stop()
            text = "Notas apagadas."
        self.companion_card.set_running(self.observations.address)
        self.companion_card.set_status("" if self.observations.running else text)

    def _active_group_name(self):
        store = self.tracker._ensure_store()
        if store is None:
            return ""
        active = store.active_class_id()
        return next((c.name for c in store.classes() if c.id == active), "")

    def _wire_objectives(self, card):
        """Conecta una tarjeta de objetivos (la de la clase en marcha y la de
        la preparacion) con los datos de Phone Notes."""
        card.on_groups = self.observations.objectives_groups
        card.on_objectives = self.observations.objectives_for
        card.on_planned = self.observations.planned_objectives
        card.on_save = self.observations.save_objectives

    def _select_group(self, class_id):
        """Se eligio un grupo en las tarjetas de Class Flow: pasa a ser el
        grupo activo en todo Hey Cam (Leaderboard, tickets, Class Flow)."""
        window = self.tracker.ensure_window()
        if window is None:
            return
        window.select_class(class_id)
        self._group_changed()

    def _open_phone_popup(self):
        """El QR de Phone Notes antes de empezar la clase: enciende las notas
        si hacia falta y espera (sin bloquear nada) a que el celular se conecte."""
        if not self.observations.running:
            self._set_companion(True)
        address = self.observations.address
        if address is None:
            return   # no se pudo encender: el motivo ya salio en la tarjeta
        dialog = PhoneNotesPopup(address, self.observations.phone_state, self.teacher_panel)
        dialog.exec()

    def _edit_active_group(self):
        store = self.tracker._ensure_store()
        if store is None or self.classflow.active:
            return
        class_id = store.active_class_id()
        if class_id is not None:
            self._edit_group(class_id)

    def _edit_group(self, class_id):
        """Abre la ventana del grupo (nombre, estudiantes, eliminar) y, al
        cerrarla, pone al dia todo lo que depende del grupo."""
        window = self.tracker.ensure_window()
        store = self.tracker._ensure_store()
        if window is None or store is None:
            return
        dialog = GroupEditor(store, class_id, self.teacher_panel)
        dialog.exec()
        if not dialog.changed:
            return
        # Si se elimino el grupo activo, el activo pasa al primero que queda
        window.select_class(store.active_class_id())
        window.refresh()
        self.classflow.refresh_setup()
        self._group_changed()

    def _new_group(self):
        window = self.tracker.ensure_window()
        if window is None:
            return False
        if window.new_class_dialog():
            self._group_changed()
            return True
        return False

    def _group_changed_elsewhere(self):
        """Se cambio de grupo en el Leaderboard: el menu lateral, Class Flow y
        la tarjeta de objetivos lo siguen."""
        self.classflow.group_changed()
        self.teacher_panel.class_page.objectives_card.refresh()
        self.teacher_panel.refresh_group_chip()
        self.observations.group_changed()
        self.hands_up.group_changed()

    def _group_changed(self):
        self.classflow.group_changed()
        self.teacher_panel.class_page.objectives_card.refresh()
        self.teacher_panel.refresh_group_chip()
        self.observations.group_changed()
        self.hands_up.group_changed()
        # La pagina que esta a la vista lee de nuevo con el grupo nuevo
        key = self.teacher_panel.current_page_key()
        if key not in (None, "leaderboard", "classflow"):
            self._on_page_shown(key)   # el Leaderboard ya se actualizo solo

    def _groups_for_chip(self):
        """Para el selector del menu lateral: ([(id, nombre)], activo, bloqueado)."""
        store = self.tracker._ensure_store()
        if store is None:
            return None
        groups = [(info.id, info.name) for info in store.classes()]
        return groups, store.active_class_id(), self.classflow.active

    def _chip_group_chosen(self, class_id):
        if not self.classflow.active:
            self._select_group(class_id)

    def _open_report(self):
        """Crea o actualiza el reporte de hoy y lo abre."""
        path, text = self.observations.write_report()
        if path is None:
            self.companion_card.set_status(text or "")
            return
        self.companion_card.set_status(f"Reporte guardado: {path.name}")
        try:
            os.startfile(path)
        except OSError:
            log.exception("No se pudo abrir el reporte")

    # ---------- barra de píldoras ----------

    def _build_pill_bar(self):
        self._ui_hidden = False  # ocultado con la voz (hide)
        self._swap = 0.0         # 0 = se ve la insignia, 1 = se ve el timer
        self._swap_target = 0.0
        self._swap_last = time.monotonic()
        self._swap_timer = QTimer(self)
        self._swap_timer.setInterval(self.SWAP_FRAME_MS)
        self._swap_timer.timeout.connect(self._swap_tick)
        self.badge = HeyCamBadge()
        self.teacher_panel = TeacherPanel()
        self.teacher_panel.host_timer(self.timer_widget)
        self.teacher_panel.host_settings(
            self.voice_widget, self.microphone_widget
        )
        self.teacher_panel.on_open = self._on_panel_open
        self.teacher_panel.on_classflow_action = self._on_classflow_action
        self.teacher_panel.on_page_shown = self._on_page_shown
        self.tracker.on_group_changed = self._group_changed_elsewhere
        self.teacher_panel.on_groups_needed = self._groups_for_chip
        self.teacher_panel.on_group_chosen = self._chip_group_chosen
        self.teacher_panel.on_new_group = self._new_group
        self.teacher_panel.on_edit_group = self._edit_active_group
        self.teacher_panel.set_help_categories(build_categories(WAKE_PHRASE))
        self.classflow.on_view = self.teacher_panel.set_class_flow
        self.classflow.host_setup = self.teacher_panel.host_class_setup
        self.classflow.show_setup = self.teacher_panel.show_class_setup
        self._show_timer = self.settings.get("show_timer_to_students")
        self.teacher_panel.set_display_options(
            {
                "show_timer_to_students": self._show_timer,
                "show_vocabulary_to_students": self.settings.get(
                    "show_vocabulary_to_students"
                ),
                "show_class_flow_to_students": self.settings.get(
                    "show_class_flow_to_students"
                ),
                "show_hands_up_to_students": self.settings.get(
                    "show_hands_up_to_students"
                ),
            }
        )
        self.teacher_panel.on_display_changed = self._on_display_changed
        self.teacher_panel.on_reset_positions = self.reset_positions
        self._apply_presenting()
        self.badge.on_click = self.teacher_panel.toggle
        self.pill_mode = pb.TimerPillMode()
        self._pill_duration = self.timer_widget.timer.duration
        self.pill_bar = PillBar()
        self.pill_bar.set_tools_visible(False)
        self.pill_bar.on_click = self._on_pill_click
        self.timer_widget.time_set.connect(self.pill_mode.arm)
        self.timer_widget.cleared.connect(self.pill_mode.disarm)

        self._pill_timer = QTimer(self)
        self._pill_timer.setInterval(100)
        self._pill_timer.timeout.connect(self._update_pill_bar)
        self._pill_timer.start()

        self.strip_halo = NeonHalo()
        self.vocabulary_help = VocabularyHelpAnchor(self.vocabulary)
        self.groups_help = GroupsHelpAnchor(self.tracker)
        self.help_card.anchor = self._help_anchor
        self.badge.reposition()
        self.pill_bar.reposition()  # mismo sitio que la insignia: se turnan
        self._update_pill_bar()

    def _update_pill_bar(self):
        timer = self.timer_widget.timer
        if timer.duration != self._pill_duration:  # tiempo fijado con la voz
            self._pill_duration = timer.duration
            self.pill_mode.arm()
        state = timer.state
        mode = self.pill_mode.update(state, time.monotonic())
        low = state == CountdownTimer.RUNNING and timer.remaining() <= 60
        # El timer solo se ve cuando hay un tiempo puesto o corriendo
        want = (
            not self._ui_hidden and self._show_timer and mode == pb.LARGE
        )
        self._swap_target = 1.0 if want else 0.0
        if self._swap != self._swap_target and not self._swap_timer.isActive():
            self._swap_last = time.monotonic()
            self._swap_timer.start()
        # Mientras se desvanece, conserva su tamaño grande (no se encoge)
        bar_mode = pb.LARGE if (want or self._swap > 0.0) else pb.SMALL
        self.pill_bar.set_timer(format_time(timer.remaining()), bar_mode, state, low)
        listening = self.voice_widget.wake_enabled
        self.badge.set_listening(listening)
        self.teacher_panel.set_listening(listening)
        self._apply_swap()

    def _swap_tick(self):
        now = time.monotonic()
        step = max(0.0, now - self._swap_last) / self.SWAP_SECONDS
        self._swap_last = now
        if self._swap < self._swap_target:
            self._swap = min(self._swap_target, self._swap + step)
        else:
            self._swap = max(self._swap_target, self._swap - step)
        self._apply_swap()
        if self._swap == self._swap_target:
            self._swap_timer.stop()
            if self._swap == 0.0:
                self.pill_bar.collapse_now()  # listo para la próxima vez

    def _apply_swap(self):
        """Fundido cruzado: la insignia sale mientras el timer entra."""
        if self._ui_hidden:
            for widget in (self.badge, self.pill_bar):
                if widget.isVisible():
                    widget.hide()
            return
        t = pb.ease(self._swap)
        # La ayuda rápida puede estar apagando alguno de los dos: se respeta
        self.pill_bar.setWindowOpacity(t * self.help_card.dim_multiplier(self.pill_bar))
        self.badge.setWindowOpacity(
            (1.0 - t) * self.help_card.dim_multiplier(self.badge)
        )
        if (t > 0.0) != self.pill_bar.isVisible():
            self.pill_bar.setVisible(t > 0.0)
        # Con la pantalla despejada la insignia no vuelve; el timer sí se ve
        badge_visible = t < 1.0 and not self._cleared
        if badge_visible != self.badge.isVisible():
            self.badge.setVisible(badge_visible)

    def _on_display_changed(self, key, value):
        """Display Settings: qué ven los estudiantes. Se recuerda."""
        self.settings.set(key, value)
        self.settings.save()
        if key == "show_timer_to_students":
            self._show_timer = value
        elif key in (
            "show_vocabulary_to_students", "show_class_flow_to_students",
            "show_hands_up_to_students",
        ):
            self._apply_presenting()

    def _apply_presenting(self):
        """Vocabulario y Class Flow se proyectan solo si los ajustes lo
        permiten Y la pantalla no está despejada. Nada se reinicia."""
        show = not self._cleared
        self.vocabulary.set_presenting(
            show and self.settings.get("show_vocabulary_to_students")
        )
        self.classflow.set_presenting(
            show and self.settings.get("show_class_flow_to_students")
        )
        hands_visible = self.settings.get("show_hands_up_to_students")
        self.hands_up.set_display_visible(hands_visible)   # oculto = sin camara
        self.hands_up.set_presenting(show and hands_visible)

    def handle_vocabulary_command(self, command):
        """Con la pantalla despejada, pedir una palabra muestra solo esa
        pieza (si los ajustes permiten proyectar el vocabulario)."""
        if (
            self._cleared
            and command.action in ("vocabulary.show", "vocabulary.list_show")
            and self.settings.get("show_vocabulary_to_students")
        ):
            self.vocabulary.set_presenting(True)
        return self.vocabulary.handle_command(command)

    def _badge_card_rect(self):
        """La tarjeta de la insignia de Hey Cam (sin su sombra), en pantalla:
        de ahí cuelga la ayuda rápida. None si la insignia no se ve."""
        if not self.badge.isVisible():
            return None
        geo = self.badge.geometry()
        scale = geo.width() / (CARD_W + 2 * MARGIN)
        shadow = round(MARGIN * scale)
        return (
            geo.x() + shadow,
            geo.y() + shadow,
            round(CARD_W * scale),
            round(CARD_H * scale),
        )

    def _strip_rect(self):
        """La franja del leaderboard (sin la lista de abajo), en pantalla. None
        si no se ve."""
        window = self.tracker.window
        if window is None or not window.isVisible():
            return None
        return window.strip_rect()

    def _strip_neon(self, level):
        rect = self._strip_rect()
        scale = rect[3] / STRIP_HEIGHT if rect else 1.0
        self.strip_halo.set_neon(level, rect, scale)

    @staticmethod
    def _rect_of(widget):
        geo = widget.geometry()
        return (geo.x(), geo.y(), geo.width(), geo.height())

    def _widget_neon(self, level, widget, radius):
        """Neón alrededor de un widget que no tiene margen para el resplandor."""
        self.strip_halo.set_neon(
            level, self._rect_of(widget), classroom_scale(), radius
        )

    def _bar_rect(self):
        bar = self.classflow.bar
        if bar is None or not bar.isVisible():
            return None
        geo = bar.geometry()
        return (geo.x(), geo.y(), geo.width(), geo.height())

    def _bar_neon(self, level):
        self.strip_halo.set_neon(level, self._bar_rect(), 1.0, CORNER_RADIUS)

    def _help_anchor(self, key):
        """De qué widget cuelga la ayuda: la del leaderboard baja desde su
        franja; las demás se deslizan debajo de la insignia de Hey Cam."""
        if key == "leaderboard":
            rect = self._strip_rect()
            if rect:
                return HelpAnchor(
                    rect, "drop",
                    (self.tracker.window, self.strip_halo), self._strip_neon,
                    hide=(self.badge, self.pill_bar),
                )
        if key == "groups":
            return HelpAnchor(
                self.groups_help.rect(), "float", (), None,
                release=self.groups_help.release,
            )
        if key == "vocabulary":
            widget = self.vocabulary_help.widget()
            rect = self._rect_of(widget)
            return HelpAnchor(
                rect, "left", (widget, self.strip_halo),
                lambda level, w=widget: self._widget_neon(level, w, 22),
                release=self.vocabulary_help.release,
            )
        if key == "hands_up":
            widget = self.hands_up.widget
            widget.set_help(True)
            rect = widget.anchor_rect()
            return HelpAnchor(
                rect, "rise", (widget,), None,
                release=lambda w=widget: w.set_help(False),
            )
        if key == "class_flow":
            bar = self.classflow.pin_for_help()
            rect = self._bar_rect()
            if rect:
                return HelpAnchor(
                    rect, "rise", (bar, self.strip_halo), self._bar_neon,
                    release=self.classflow.unpin_after_help,
                )
            self.classflow.unpin_after_help()
        rect = self._badge_card_rect()
        if rect:
            return HelpAnchor(rect, "side", (self.badge,), self.badge.set_neon)
        return None

    def handle_help_command(self, command):
        """"timer help", "class flow help"... abren la tarjeta de ayuda rápida
        en la pantalla del aula; "close help" la cierra."""
        if command.action == "help.close":
            return self.help_card.close_card()
        if command.action == "help.show":
            title = self.help_card.show_topic(command.text)
            return f"Ayuda: {title}" if title else None
        return None

    def handle_display_command(self, command):
        """"hide/show class flow" y "hide/show vocabulary": mueven el mismo
        interruptor de Display Settings (se ve en el panel y se recuerda)."""
        target = TARGETS.get(command.text)
        if target is None:
            return None
        key = target[0]
        show = command.action == "display.show"
        _, change, message = plan_display(
            command.text, show, self.settings.get(key), self._cleared
        )
        if change:
            self.teacher_panel.set_display_options({key: show})
            self._on_display_changed(key, show)
        return message

    def clear_screen(self):
        """Oculta todo lo que ven los estudiantes, salvo un timer en marcha.
        Solo se deja de proyectar: nada se detiene ni se reinicia."""
        if self._cleared:
            return "La pantalla ya está despejada"
        self._cleared = True
        self._cleared_seen = self.tracker.clear_for_students()
        self._apply_presenting()
        self._apply_swap()
        return "Pantalla despejada"

    def restore_screen(self):
        """Vuelve a mostrar lo que estaba visible antes de despejar."""
        if not self._cleared:
            return "La pantalla no estaba despejada"
        self._cleared = False
        seen, self._cleared_seen = self._cleared_seen, None
        self._apply_presenting()
        self.tracker.restore_for_students(seen)
        self._apply_swap()
        return "Pantalla restaurada"

    def _on_page_shown(self, key):
        """Una pagina del panel se eligio: Smart Grouping aloja su panel."""
        if key == "grouping":
            panel = self.tracker.ensure_groups_panel()
            if panel is not None:
                self.teacher_panel.host_grouping(panel)
                panel.show_panel()
        elif key == "help":
            self.teacher_panel.set_help_categories(build_categories(WAKE_PHRASE))
        elif key == "leaderboard":
            window = self.tracker.ensure_window()
            if window is not None:
                self.teacher_panel.host_leaderboard(window.body)
                window.refresh()
        elif key == "vocabulary":
            panel = self.vocabulary.ensure_panel()
            if panel is not None:
                self.teacher_panel.host_vocabulary(panel)
                panel.show_panel()
        elif key == "rewards":
            self._show_rewards()
        elif key == "handsup":
            self.hands_up.show_page()

    def _on_class_start(self):
        self.vocabulary.new_class()
        self.hands_up.class_started()

    def _on_class_completed(self):
        """Una clase terminó completa: se prepara el resumen del vocabulario y,
        un momento después (para que se vea «Class finished»), empieza sola la
        pantalla de Reward time si hoy toca."""
        self.vocabulary.class_completed()
        try:
            self.observations.class_completed()
        except Exception:  # las notas nunca deben tumbar la app
            log.exception("No se pudo guardar el reporte de observaciones")
        try:
            self._show_class_end()
        except Exception:  # el cuadro nunca debe tumbar la app
            log.exception("No se pudo mostrar el cuadro de fin de clase")
        QTimer.singleShot(AUTO_REWARD_DELAY_MS, self._auto_reward_time)

    def _show_class_end(self):
        """EXPLORATORIO: al completar la clase, ofrece enviar los resumenes."""
        summary = self.vocabulary.summary
        words = summary.word_count() if summary is not None else 0
        notes = self.observations.today_count()
        if words == 0 and notes == 0:
            return   # nada que enviar: no se molesta al docente
        dialog = ClassEndDialog(words, notes)
        dialog.on_prepare = self._prepare_class_email
        self._class_end_dialog = dialog   # que no se pierda mientras se ve
        dialog.present()

    def _prepare_class_email(self, vocab, notes):
        """Deja el reporte junto al PDF y abre el correo y la carpeta."""
        summary = self.vocabulary.summary
        report = None
        if notes:
            folder = summary.folder() if summary is not None else None
            report, text = self.observations.write_report(folder=folder)
            if report is None and text:
                self.companion_card.set_status(text)
        pdf = None
        if vocab and summary is not None:
            pdf = summary.send_email(
                open_folder=False,
                subject=f"Class report - {date.today():%d/%m/%Y}",
            )
            show_files([pdf, report])   # una carpeta con los dos ya seleccionados

    def _auto_reward_time(self):
        try:
            text = self.reward_time.start(auto=True)
        except Exception:  # el Reward time nunca debe tumbar la app
            log.exception("No se pudo empezar el Reward time solo")
            return
        if text:
            self.voice_widget.set_status(text)

    def _refresh_leaderboard(self):
        """Despues de cobrar un premio, el marcador muestra los tickets nuevos."""
        window = self.tracker.window
        if window is not None:
            window.refresh()

    def _show_rewards(self):
        """La pagina Rewards se crea la primera vez que se abre."""
        if self.rewards_page is None:
            store = self.tracker._ensure_store()
            if store is None:
                return
            self.rewards_page = RewardsPage(store)
            self.teacher_panel.host_rewards(self.rewards_page)
        else:
            self.rewards_page.reload()

    def _on_classflow_action(self, name):
        """Botones de la página de Class Flow del panel."""
        if name == "pause":
            self.classflow.toggle_pause()
        elif name == "skip":
            self.classflow.skip_stage()
        elif name == "end":
            self.classflow.end_class()
        elif name == "setup":
            self.classflow.open_setup()

    def _on_panel_open(self, key):
        """Herramientas del panel que todavía abren su ventana de siempre."""
        if key == "classflow":
            self.classflow.open_setup()
        elif key == "quit":
            self.close()  # guarda y suelta todo, como la ✕ de antes
            QGuiApplication.quit()
        elif key == "screen":
            self.show_screen_menu()
        elif key == "help":
            self.show_help()
        else:
            name = {"leaderboard": "tickets", "grouping": "groups"}.get(key, key)
            self._on_pill_click(name)

    def _on_pill_click(self, name):
        if name == "timer":
            self.timer_widget.toggle()
        elif name == "tickets":
            self.teacher_panel.show_page("leaderboard")
        elif name == "groups":
            self.teacher_panel.show_page("grouping")
        elif name == "vocabulary":
            self.teacher_panel.show_page("vocabulary")
        elif name == "settings":
            self.toggle_settings()

    def toggle_settings(self):
        """El panel del profesor: se abre y se cierra con el mismo gesto."""
        self.teacher_panel.toggle()

    def show_settings(self):
        self.teacher_panel.present()

    # ---------- configuración guardada ----------

    def restore_settings(self):
        self.timer_widget.sound_button.setChecked(self.settings.get("sound_enabled"))
        set_classroom_screen(self.settings.get("classroom_screen"))

        saved_microphone = self.settings.get("microphone")
        if saved_microphone:
            combo = self.microphone_widget.device_combo
            position = combo.findData(saved_microphone)
            if position >= 0:
                combo.setCurrentIndex(position)

    def on_microphone_chosen(self, index):
        name = self.microphone_widget.device_combo.itemData(index)
        if name:
            self.settings.set("microphone", name)
            self.settings.save()

    def save_settings(self):
        self.settings.set("sound_enabled", self.timer_widget.sound_enabled)
        if not self.settings.save():
            print(self.settings.problem)

    # ---------- ventana ----------

    def on_timer_finished(self):
        """Si el tiempo termina con la barra oculta (hide timer), la trae de
        vuelta; el parpadeo se ve sin quitarle el teclado a nadie."""
        self._ui_hidden = False
        self._update_pill_bar()

    def on_voice_model_loaded(self, recognizer):
        """Cuando el modelo de voz termina de cargar, el vocabulario revisa
        cuáles de sus palabras se pueden decir."""
        self.vocabulary.on_voice_model_ready()

    def handle_timer_command(self, command):
        return execute_timer_command(self.timer_widget, command)

    def handle_window_command(self, command):
        action = command.action
        if action == "window.hide":
            self._ui_hidden = True
            self.teacher_panel.hide()
            self.badge.hide()
            self.pill_bar.hide()
            return "Barra oculta"
        if action == "window.show":
            self._ui_hidden = False
            self._update_pill_bar()
            return "Barra visible"
        if action == "window.compact":
            self.teacher_panel.hide()
            return "Ajustes ocultos"
        if action == "window.full":
            self.show_settings()
            return "Ajustes visibles"
        if action == "window.clear":
            return self.clear_screen()
        if action == "window.restore":
            return self.restore_screen()
        return None

    def choose_classroom_screen(self, screen):
        set_classroom_screen(screen.name())
        self.settings.set("classroom_screen", screen.name())
        self.settings.save()
        self.reset_positions()  # todo lo que ven los estudiantes pasa a la nueva pantalla

    def reset_positions(self):
        """Pone lo que ven los estudiantes en su sitio de siempre dentro de la
        pantalla del aula: insignia, timer, barra de Class Flow, franja de
        tickets y widget de vocabulario."""
        self.badge.reposition()
        self.pill_bar.reposition()
        bar = self.classflow.bar
        if bar is not None and bar.isVisible():
            bar.reposition()
        self.tracker.reset_position()
        self.vocabulary.reset_position()
        self.hands_up.reposition()

    def show_help(self):
        # La ventana de ayuda se crea una vez y se reutiliza
        if not hasattr(self, "help_dialog"):
            self.help_dialog = HelpDialog(self, WAKE_PHRASE)
        self.help_dialog.show()
        self.help_dialog.raise_()
        self.help_dialog.activateWindow()

    def show_screen_menu(self):
        # Se lee la lista de pantallas cada vez, por si el usuario
        # conectó o desconectó un televisor mientras la app estaba abierta
        menu = QMenu(self)
        header = menu.addAction("Pantalla del aula (marcador, mensajes y grupos):")
        header.setEnabled(False)  # solo es un título, en gris
        screens = QGuiApplication.screens()
        current_classroom = classroom_screen()
        for number, screen in enumerate(screens, start=1):
            size = screen.size()
            action = menu.addAction(
                f"Pantalla {number} - {size.width()}x{size.height()}"
            )
            action.setCheckable(True)
            action.setChecked(screen.name() == current_classroom.name())
            action.triggered.connect(
                lambda checked=False, target=screen: self.choose_classroom_screen(target)
            )

        menu.exec(QCursor.pos())

    def closeEvent(self, event):
        # Guarda la configuración, suelta el micrófono y espera a los hilos
        self._pill_timer.stop()
        self._swap_timer.stop()
        self.teacher_panel.close()
        self.pill_bar.close()
        self.help_card.close()
        self.strip_halo.close()
        self.vocabulary_help.close()
        self.groups_help.close()
        self.badge.close()
        self.settings.set("tracker", self.tracker.state())
        self.observations.close()
        self.reward_time.close()
        self.classflow.close()
        self.hands_up.close()
        self.tracker.close()
        self.vocabulary.close()
        self.save_settings()
        self.voice_widget.shutdown()
        self.microphone_widget.shutdown()
        super().closeEvent(event)
