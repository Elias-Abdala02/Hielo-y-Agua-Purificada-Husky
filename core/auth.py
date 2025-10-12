import os
import sys

# --- PIN de respaldo ---
_DEFAULT_PIN = "husky"

def _get_expected_pin() -> str:
    return os.environ.get("HUSKY_ADMIN_PIN", _DEFAULT_PIN)

def verify_pin(pin: str) -> bool:
    if pin is None:
        return False
    return pin.strip() == _get_expected_pin()

def pin_hint() -> str:
    env = os.environ.get("HUSKY_ADMIN_PIN")
    return "(PIN configurado por HUSKY_ADMIN_PIN)" if env else "(PIN por defecto: husky)"

# --- Biometría (macOS) ---
def biometrics_available() -> bool:
    return sys.platform == "darwin"

def verify_biometrics(localized_reason: str = "Autorización requerida") -> bool | None:
    if sys.platform != "darwin":
        return None
    try:
        from Foundation import NSRunLoop, NSDate
        from LocalAuthentication import LAContext, LAPolicyDeviceOwnerAuthentication
    except Exception:
        return None
    ctx = LAContext.alloc().init()
    box = {"done": False, "ok": False}
    def reply(success, error):
        box["ok"] = bool(success)
        box["done"] = True
    ctx.evaluatePolicy_localizedReason_reply_(
        LAPolicyDeviceOwnerAuthentication, localized_reason, reply
    )
    from Foundation import NSRunLoop, NSDate
    rl = NSRunLoop.currentRunLoop()
    ticks = 200
    while not box["done"] and ticks > 0:
        rl.runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(0.1))
        ticks -= 1
    return box["ok"] if box["done"] else False

# --- Roles / permisos (macOS) ---
def is_admin_user() -> bool:
    """
    True si el usuario actual pertenece al grupo 'admin' (macOS).
    En otras plataformas devuelve True (permitir) por ahora.
    """
    if sys.platform != "darwin":
        return True
    try:
        import grp
        admin_gid = grp.getgrnam("admin").gr_gid
        return admin_gid in os.getgroups()
    except Exception:
        return False
