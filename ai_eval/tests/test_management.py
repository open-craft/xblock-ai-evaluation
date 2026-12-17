"""Tests for the ai_eval_list_block_api_keys management command."""
import io
import sys
from unittest.mock import Mock, patch

from django.core.management import call_command
from xblock.field_data import DictFieldData

from ai_eval import ShortAnswerAIEvalXBlock
from ai_eval.supported_models import SupportedModels
from ai_eval.management.commands.ai_eval_list_block_api_keys import block_key_status
from ai_eval.tests.xblock_fakes import ToyRuntime


def _block(location, api_key, settings):
    """Build a Short Answer block with the given stored key and ai_eval settings."""
    block = ShortAnswerAIEvalXBlock(
        ToyRuntime(),
        DictFieldData({"model": SupportedModels.GPT4O.value, "model_api_key": api_key}),
        Mock(usage_id="block-v1:Org+C+R+type@shortanswer_ai_eval+block@b"),
    )
    block._get_settings = Mock(return_value=settings)  # pylint: disable=protected-access
    block.location = location
    return block


def test_lists_only_blocks_with_a_key_and_never_prints_it():
    """Only blocks with a stored key are listed, with their global-key status, never the key."""
    blocks = [
        _block("loc-a", "SECRET-A", {"GPT4O_API_KEY": "global"}),
        _block("loc-b", "SECRET-B", {}),
        _block("loc-c", "", {}),
    ]
    store = Mock()
    store.get_items.side_effect = lambda course_key, qualifiers: (
        blocks if qualifiers["category"] == "shortanswer_ai_eval" else []
    )
    # Open edX modules are not installed in this package's test env.
    fake_modules = {
        "xmodule.modulestore.django": Mock(modulestore=Mock(return_value=store)),
        "opaque_keys.edx.keys": Mock(CourseKey=Mock(from_string=str)),
    }
    out, err = io.StringIO(), io.StringIO()

    with patch.dict(sys.modules, fake_modules):
        call_command("ai_eval_list_block_api_keys", "--course", "course-v1:Org+C+R", stdout=out, stderr=err)

    lines = out.getvalue().splitlines()
    assert lines == [
        "course_id,usage_key,model,global_key",
        f"course-v1:Org+C+R,loc-a,{SupportedModels.GPT4O.value},ok",
        f"course-v1:Org+C+R,loc-b,{SupportedModels.GPT4O.value},MISSING",
    ]
    assert "SECRET" not in out.getvalue() + err.getvalue()
    assert "2 block(s) with a per-block key; 1 without a global key" in err.getvalue()


def test_clear_removes_key_and_publishes_only_clean_blocks():
    """--clear drops the key; a block with other pending edits is not published."""
    clean, dirty = _block("loc-a", "SECRET-A", {}), _block("loc-b", "SECRET-B", {})
    store = Mock()
    store.get_items.side_effect = lambda course_key, qualifiers: (
        [clean, dirty] if qualifiers["category"] == "shortanswer_ai_eval" else []
    )
    store.has_published_version.return_value = True
    store.has_changes.side_effect = lambda block: block is dirty
    fake_modules = {
        "xmodule.modulestore": Mock(ModuleStoreEnum=Mock(UserID=Mock(mgmt_command=-1))),
        "xmodule.modulestore.django": Mock(modulestore=Mock(return_value=store)),
        "opaque_keys.edx.keys": Mock(CourseKey=Mock(from_string=str)),
    }
    err = io.StringIO()

    with patch.dict(sys.modules, fake_modules):
        call_command(
            "ai_eval_list_block_api_keys", "--course", "c", "--clear", stdout=io.StringIO(), stderr=err
        )

    assert clean.model_api_key == "" and dirty.model_api_key == ""
    assert store.update_item.call_count == 2
    store.publish.assert_called_once_with("loc-a", -1)
    assert "Cleared 2 key(s); 1 published" in err.getvalue()


def test_settings_fall_back_to_django_without_settings_service(settings):
    """Modulestore runtimes in a management command have no settings service; keys must still resolve."""
    settings.XBLOCK_SETTINGS = {"ai_eval": {"GPT4O_API_KEY": "global"}}
    block = ShortAnswerAIEvalXBlock(
        ToyRuntime(), DictFieldData({"model": SupportedModels.GPT4O.value}), Mock(usage_id="u")
    )
    with patch.object(block.runtime, "service", return_value=None), \
            patch("ai_eval.base.get_site_configuration_value", return_value=None):
        assert block_key_status(block) == "ok"
