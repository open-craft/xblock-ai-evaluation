"""
List AI Evaluation blocks that still store a per-block model API key.

The per-block key is deprecated and ignored: keys now come only from site configuration
or ``XBLOCK_SETTINGS["ai_eval"]`` (``<SLOT>_API_KEY``). It never prints or moves key values.
Use it to find blocks whose model has no operator-level key yet; with ``--clear`` it also removes
the stored key so it stops appearing in course exports.

Run it in Studio (CMS): ``./manage.py cms ai_eval_list_block_api_keys [--clear]``.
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
    """Audit, and optionally clear, per-block model API keys."""

    help = __doc__

    def add_arguments(self, parser):
        parser.add_argument("--course", action="append", default=[], help="Course key to check; repeatable.")
        parser.add_argument("--clear", action="store_true", help="Remove the stored key from each listed block.")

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
        found = missing = cleared = 0
        for course_key in course_keys:
            for category in _BLOCK_CATEGORIES:
                for block in store.get_items(course_key, qualifiers={"category": category}):
                    if not block.model_api_key:
                        continue
                    status = block_key_status(block)
                    found += 1
                    missing += status == "MISSING"
                    self.stdout.write(f"{course_key},{block.location},{block.model},{status}")
                    if options["clear"]:
                        cleared += self._clear(store, block)
        self.stderr.write(f"{found} block(s) with a per-block key; {missing} without a global key for their model.")
        if options["clear"]:
            self.stderr.write(
                f"Cleared {found} key(s); {cleared} published. Blocks with other unpublished edits were left as "
                "drafts: the key stays in the published version until an author publishes them."
            )

    @staticmethod
    def _clear(store, block) -> bool:
        """Remove the stored key; republish only if the block had no other pending edits. Return True if published."""
        from xmodule.modulestore import ModuleStoreEnum  # pylint: disable=import-error,import-outside-toplevel

        user_id = ModuleStoreEnum.UserID.mgmt_command
        # Publishing a block with pending author edits would push those live too, so leave those as drafts.
        publish = store.has_published_version(block) and not store.has_changes(block)
        del block.model_api_key  # back to default, so it is dropped from OLX entirely
        store.update_item(block, user_id)
        if publish:
            store.publish(block.location, user_id)
        return publish
