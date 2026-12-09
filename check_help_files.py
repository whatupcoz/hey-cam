"""Solo revisa (no cambia nada): dice cual archivo no es la version que esperaba el patch."""
import hashlib, os

OLD = {'core/class_flow_view.py': '34130ed7719b860d16e2d02e5562627f15f2a70159e207989ffd0f42a6138d6a', 'interface/class_flow_bar.py': 'eff9643c0699a60143b5712e30f18098b3c3fea42afd6a9b86163f565544ecd2', 'interface/class_flow_controller.py': '70d6df7e4c0de5d281b731f51c779e9e79a4ff2a52ed27a7c9e552dfe2cf2859', 'core/help_motion.py': 'ba7a60e60afd58d9e2f90c2327b70a9a0b350cfe0e079369710b2ce0b65dbd3a', 'tests/test_help_motion.py': 'c409009e487abef910ceb2cc843b4d423005153926f99c6bd32eada4b36e3da6', 'interface/neon.py': '579c5edd7dd578917f989c5425aa3c65c3c77e78d5f959110b231aaef30c8505', 'interface/quick_help_card.py': 'c62a70fcafcd5184556643d4e4bfabc2b06fc1c06256b1da40a5f9ca326e7464', 'interface/app_controller.py': '975ffdb86b054796870aa29f6afab1b85001b15f4453f5af1df1767f4133f0c4'}

for rel, sha in OLD.items():
    path = os.path.join(os.getcwd(), rel)
    if not os.path.exists(path):
        print("FALTA  ", rel)
        continue
    raw = open(path, "rb").read().replace(b"\r\n", b"\n")
    print("OK     " if hashlib.sha256(raw).hexdigest() == sha else "DISTINTO", rel)
