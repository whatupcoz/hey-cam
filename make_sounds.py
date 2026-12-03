"""Genera los sonidos de Hey Cam como archivos .wav (se ejecuta una sola vez).

Los .wav se guardan en assets/sounds y se reproducen con el reproductor
normal de Windows. Para cambiar un sonido, se cambian las notas de abajo y
se vuelve a ejecutar este archivo.
"""
import math
import struct
import wave
from pathlib import Path

RATE = 44100
LEAD_MS = 150  # silencio al inicio: deja que la salida de audio despierte
TAIL_MS = 50   # silencio al final
FADE_MS = 8    # entrada y salida suaves, para que no haya chasquidos
VOLUME = 0.5   # 1.0 = volumen máximo del archivo

# Cada sonido es una lista de notas: (frecuencia en Hz, duración en ms)
SOUNDS = {
    "wake": [(880, 120)],            # oyó la frase de activación
    "ok": [(784, 80), (1047, 110)],  # entendió el comando
    "error": [(330, 260)],           # oyó algo, pero no era un comando válido
}


def silence(ms):
    return [0.0] * int(RATE * ms / 1000)


def tone(frequency, ms):
    count = int(RATE * ms / 1000)
    fade = int(RATE * FADE_MS / 1000)
    samples = []
    for i in range(count):
        gain = min(1.0, i / fade, (count - 1 - i) / fade)
        samples.append(math.sin(2 * math.pi * frequency * i / RATE) * gain)
    return samples


def write_wav(path, samples):
    frames = b"".join(
        struct.pack("<h", int(max(-1.0, min(1.0, s * VOLUME)) * 32767))
        for s in samples
    )
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(frames)


def main():
    folder = Path(__file__).parent / "assets" / "sounds"
    folder.mkdir(parents=True, exist_ok=True)
    for name, notes in SOUNDS.items():
        samples = silence(LEAD_MS)
        for frequency, ms in notes:
            samples += tone(frequency, ms)
        samples += silence(TAIL_MS)
        path = folder / f"{name}.wav"
        write_wav(path, samples)
        print(f"Creado {path} ({len(samples) * 1000 // RATE} ms)")


if __name__ == "__main__":
    main()