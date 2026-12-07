"""The integration loads in Home Assistant and its texts exist in every language."""
import json
import re
from pathlib import Path

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType

DOMAIN = "cozify_hub"
BASE = Path(__file__).resolve().parent.parent / "custom_components" / DOMAIN


def _flat(d, prefix=""):
    out = {}
    for k, v in d.items():
        out.update(_flat(v, f"{prefix}{k}.") if isinstance(v, dict) else {f"{prefix}{k}": v})
    return out


async def test_adding_a_hub_starts_with_the_email_step(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "user"


def test_every_text_exists_in_all_three_languages_with_the_same_placeholders():
    base = _flat(json.loads((BASE / "translations" / "en.json").read_text(encoding="utf-8")))
    assert base == _flat(json.loads((BASE / "strings.json").read_text(encoding="utf-8")))
    for lang in ("fi", "sv"):
        got = _flat(json.loads((BASE / "translations" / f"{lang}.json").read_text(encoding="utf-8")))
        assert set(got) == set(base), lang
        for key, text in got.items():
            assert sorted(re.findall(r"{(\w+)}", text)) == sorted(re.findall(r"{(\w+)}", base[key])), (lang, key)
