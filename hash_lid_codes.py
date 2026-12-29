"""One-off: replace stored plain lid codes with hashes. Printed codes keep working."""
from app import app
from models import db, Bottle

with app.app_context():
    changed = 0
    for bottle in Bottle.query.all():
        if bottle.code and not bottle.code.startswith("scrypt:"):
            bottle.set_code(bottle.code.upper())
            changed += 1
    db.session.commit()
    print(f"hashed {changed} lid codes")
