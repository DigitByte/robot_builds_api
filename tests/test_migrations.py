import pytest
from flask_migrate import upgrade
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from robot_builds_api.extensions import db


def test_migrated_schema(app):
    with app.app_context():
        assert (
            db.session.scalar(text("SELECT version_num FROM alembic_version"))
            == "316424030cb9"
        )
        assert db.session.scalar(text("PRAGMA foreign_keys")) == 1
        (fk,) = inspect(db.engine).get_foreign_keys("robot_builds")
        assert (
            fk["constrained_columns"],
            fk["referred_table"],
            fk["referred_columns"],
        ) == (["user_id"], "users", ["id"])
        db.session.execute(
            text("INSERT INTO users(email,password_hash) VALUES ('fixture','unused')")
        )
        db.session.commit()
        upgrade()
        assert (
            db.session.scalar(text("SELECT role FROM users WHERE email='fixture'"))
            == "user"
        )
        for owner in [None, 99]:
            with pytest.raises(IntegrityError):
                db.session.execute(
                    text(
                        "INSERT INTO robot_builds(name,user_id) VALUES ('test', :owner)"
                    ),
                    {"owner": owner},
                )
            db.session.rollback()


def test_upgrade_keeps_owned_build_and_rejects_collisions(app):
    from flask_migrate import downgrade

    with app.app_context():
        downgrade(revision="0002")
        db.session.execute(
            text(
                "INSERT INTO users(email,password_hash) VALUES (' A ', 'fixture'), ('a','fixture')"
            )
        )
        db.session.execute(
            text("INSERT INTO robot_builds(name,user_id) VALUES ('Scout',1)")
        )
        db.session.commit()
        with pytest.raises(SystemExit) as failure:
            upgrade()
        assert "conflicting" in str(failure.value.__context__)
        assert db.session.scalar(text("SELECT count(*) FROM users")) == 2
        db.session.execute(text("UPDATE users SET email='b' WHERE id=2"))
        db.session.commit()
        upgrade()
        assert (
            db.session.scalar(
                text("SELECT email FROM users JOIN robot_builds ON users.id=user_id")
            )
            == "a"
        )
        assert db.session.scalar(text("PRAGMA foreign_keys")) == 1
