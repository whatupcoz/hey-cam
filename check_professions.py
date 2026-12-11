"""Solo revisa (no cambia nada): dice cuales palabras de las carreras NO conoce
el modelo de voz, porque esas no se podrian decir por voz."""
import sys

from core.professions import PROFESSIONS
from voice.speech_recognition import CommandRecognizer

try:
    recognizer = CommandRecognizer()
except Exception as error:
    print("No se pudo cargar el modelo de voz:", error)
    sys.exit(1)

words = ["profession", "career"]
for career, _ in PROFESSIONS:
    words.extend(career.split())
words = list(dict.fromkeys(words))
unknown = [w for w in words if not recognizer.knows_word(w)]

print()
print("Palabras revisadas:", len(words))
if not unknown:
    print("TODAS las palabras las conoce el modelo de voz.")
else:
    print("El modelo NO conoce estas palabras:", ", ".join(unknown))
    print()
    for career, _ in PROFESSIONS:
        missing = [w for w in career.split() if w in unknown]
        if missing:
            print(f"  No se podra decir por voz: {career}   (falla: {', '.join(missing)})")
