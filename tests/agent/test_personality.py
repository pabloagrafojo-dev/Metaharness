from agro.agent import personality
from agro.policy.modes import Mode


def test_inventory_follows_the_permission_mode() -> None:
    ask = personality.inventory(Mode.ASK)
    assert "write_file" in ask.split("con permiso")[1]
    assert "memoria_guardar" in ask.split("sin preguntar")[1].split("\n")[0]
    read_only = personality.inventory(Mode.READ_ONLY)
    assert "Bloqueado en este modo" in read_only and "write_file" in read_only.split("Bloqueado")[1]


def test_upcoming_abilities_are_declared_missing_until_their_tool_exists() -> None:
    text = personality.inventory(Mode.AUTO)
    assert "Todavía no puedes" in text and "hablar y escuchar por voz" in text
    assert "controlar el PC" not in text and "raton" in text


def test_instructions_name_and_honesty() -> None:
    text = personality.instructions("Proyecto X", Mode.ASK, "charla")
    assert text.startswith("Eres AGRO") and "Proyecto X" in text and "No puedes mentir" in text


def test_professional_role_and_task_specific_delegation() -> None:
    text = personality.instructions("Proyecto X", Mode.ASK)
    assert "arquitecto de software" in text and "full stack" in text
    assert "junior" not in text and "criterios de aceptación" in text


def test_agro_calls_the_owner_by_the_name_in_the_profile() -> None:
    from agro.agent import personality
    from agro.app import profile
    from agro.policy.modes import Mode
    assert "se llama" not in personality.instructions("demo", Mode.ASK)
    profile.set_owner_name("  Lucía  ")
    assert "Tu usuario se llama Lucía" in personality.instructions("demo", Mode.ASK)
