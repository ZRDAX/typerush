import pytest
from pydantic import ValidationError

from backend.app.api.schemas import ProfileCreate, ProfilePatch, UserSettingsPatch


def test_profile_username_accepts_existing_rules() -> None:
    profile = ProfileCreate(username="nyx_kai", display_name="Nyx Kai")

    assert profile.username == "nyx_kai"


@pytest.mark.parametrize("username", ["ab", "contains.dot", "has space", "a" * 31])
def test_profile_username_rejects_invalid_values(username: str) -> None:
    with pytest.raises(ValidationError):
        ProfileCreate(username=username)


def test_profile_patch_cannot_change_auth_owned_fields() -> None:
    with pytest.raises(ValidationError):
        ProfilePatch.model_validate({"email": "attacker@example.com"})


def test_settings_reject_unknown_or_invalid_values() -> None:
    with pytest.raises(ValidationError):
        UserSettingsPatch.model_validate({"theme": "neon"})
    with pytest.raises(ValidationError):
        UserSettingsPatch.model_validate({"rating": 5000})
