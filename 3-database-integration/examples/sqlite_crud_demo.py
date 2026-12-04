from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import DeviceRow


def main() -> None:
    with TemporaryDirectory() as directory:
        engine = create_engine(f"sqlite:///{Path(directory) / 'crud.db'}")
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as session, session.begin():
                device = DeviceRow(
                    device_id="DEMO-1",
                    name="Demo router",
                    device_type="router",
                    ip_address="192.168.1.1",
                    status="online",
                )
                session.add(device)
                session.flush()
                print("Create: added DEMO-1")
                found = session.scalar(
                    select(DeviceRow).where(DeviceRow.device_id == "DEMO-1")
                )
                if found is None:
                    raise RuntimeError("Demo device was not found")
                print(f"Read: {found.device_id}, {found.status}")
                found.status = "offline"
                print(f"Update: {found.device_id} is {found.status}")
                session.delete(found)
                session.flush()
                print("Delete: removed DEMO-1 from the temporary database")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
