"""
List AI Evaluation blocks that still store a per-block model API key.

The per-block key is deprecated and ignored: keys now come only from site configuration
or ``XBLOCK_SETTINGS["ai_eval"]`` (``<SLOT>_API_KEY``). This command is read-only; it never
prints or moves key values. Use it to find blocks whose model has no operator-level key yet.

Run it in Studio (CMS): ``./manage.py cms ai_eval_list_block_api_keys``.
"""
from django.core.management.base import BaseCommand

from ai_eval.tasks import _BLOCK_CATEGORIES


def block_key_status(block) -> str:
    """Return "ok" if the block's model resolves without its own key, else "MISSING"."""
    # pylint: disable=protected-access
    if block._is_custom_llm_service_enabled() or block.get_model_api_key():
        return "ok"
    return "MISSING"


class Command(BaseCommand):
    """Read-only audit of per-block model API keys."""

    help = __doc__

    def add_arguments(self, parser):
        parser.add_argument("--course", action="append", default=[], help="Course key to check; repeatable.")

    def handle(self, *args, **options):
        # pylint: disable=import-error,import-outside-toplevel
        from opaque_keys.edx.keys import CourseKey
        from xmodule.modulestore.django import modulestore

        store = modulestore()
        # shortcut: courses only (not content libraries) and the default LMS site's config; extend if needed.
        course_keys = [CourseKey.from_string(c) for c in options["course"]] or [
            summary.id for summary in store.get_course_summaries()
        ]
        self.stdout.write("course_id,usage_key,model,global_key")
        found = missing = 0
        for course_key in course_keys:
            for category in _BLOCK_CATEGORIES:
                for block in store.get_items(course_key, qualifiers={"category": category}):
                    if not block.model_api_key:
                        continue
                    status = block_key_status(block)
                    found += 1
                    missing += status == "MISSING"
                    self.stdout.write(f"{course_key},{block.location},{block.model},{status}")
        self.stderr.write(f"{found} block(s) with a per-block key; {missing} without a global key for their model.")
