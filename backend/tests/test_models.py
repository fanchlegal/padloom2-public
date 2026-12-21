import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, create_engine, select

from models import BlockFlow, Device, Project, View, Widget
from packs.dmx import entities as domain_entities
from factories import make_fixture, make_scene


@pytest.fixture
def session():
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(Project(id=1, name="Défaut"))
        s.commit()
        yield s


def test_view_widget_block_flow_relationships(session):
    view = View(name="Live Set 1")
    session.add(view)
    session.commit()

    widget = Widget(view_id=view.id, kind="pad", layout={"col": 0, "row": 0})
    session.add(widget)
    session.commit()

    block_flow = BlockFlow(widget_id=widget.id, graph_data={"nodes": [], "edges": []})
    session.add(block_flow)
    session.commit()

    session.refresh(view)
    session.refresh(widget)
    assert view.widgets == [widget]
    assert widget.block_flow.id == block_flow.id


def test_device_kinds_are_independent_entities(session):
    device = Device(name="Univers 1", kind="dmx_artnet", config={"host": "192.168.1.50", "universe": 0})
    session.add(device)
    session.commit()

    found = session.exec(select(Device).where(Device.kind == "dmx_artnet")).one()
    assert found.name == "Univers 1"


def test_widget_requires_existing_view(session):
    session.add(Widget(view_id=999, kind="pad"))
    with pytest.raises(IntegrityError):
        session.commit()


def test_block_flow_is_unique_per_widget(session):
    view = View(name="Live Set 1")
    session.add(view)
    session.commit()
    widget = Widget(view_id=view.id, kind="pad")
    session.add(widget)
    session.commit()

    session.add(BlockFlow(widget_id=widget.id))
    session.commit()

    session.add(BlockFlow(widget_id=widget.id))
    with pytest.raises(IntegrityError):
        session.commit()


def test_deleting_view_cascades_to_widget_and_block_flow(session):
    view = View(name="Live Set 1")
    session.add(view)
    session.commit()
    widget = Widget(view_id=view.id, kind="pad")
    session.add(widget)
    session.commit()
    session.add(BlockFlow(widget_id=widget.id))
    session.commit()

    session.delete(view)
    session.commit()

    assert session.exec(select(Widget)).all() == []
    assert session.exec(select(BlockFlow)).all() == []


def test_a_fixture_pointing_at_a_missing_device_is_accepted_and_detected_at_runtime(session):
    # R3 (DEC-77) : la clé étrangère fixture -> device disparaît avec la table dédiée. Une
    # référence morte n'empêche plus l'écriture ; c'est le bloc qui s'en aperçoit à l'envoi.
    # Compromis assumé pour un outil local, mono-opérateur.
    session.add(make_fixture(name="Proj. 1", device_id=999, base_channel=1))
    session.commit()

    fixture = domain_entities.fixtures(session)[0]
    assert fixture.device_id == 999
    assert session.get(Device, 999) is None


def test_deleting_a_project_cascades_to_its_entities(session):
    # La cascade passe désormais par le projet (Project.entities) et non plus par le Device.
    project = Project(name="Spectacle")
    session.add(project)
    session.commit()
    session.refresh(project)
    device = Device(name="Univers 1", kind="dmx_artnet", config={}, project_id=project.id)
    session.add(device)
    session.commit()
    session.add(
        make_fixture(name="Proj. 1", device_id=device.id, base_channel=1,
                     roles={"red": 0}, project_id=project.id)
    )
    session.commit()

    session.delete(project)
    session.commit()

    assert domain_entities.fixtures(session) == []


def test_entity_stores_its_payload_as_json(session):
    scene = make_scene(name="Bleu nuit", entries=[{"device_id": 1, "channel": 1, "value": 200}])
    session.add(scene)
    session.commit()
    session.refresh(scene)

    assert scene.kind == "scene"
    assert domain_entities.Scene.of(scene).entries == [{"device_id": 1, "channel": 1, "value": 200}]
