from django.db.models.signals import m2m_changed, post_delete, post_save

from .registry import KINDS


def _reindex(obj):
    from .index import index_object

    index_object(obj)


def _on_save(sender, instance, raw=False, **kwargs):
    if not raw:
        _reindex(instance)


def _on_translation_save(sender, instance, raw=False, **kwargs):
    if not raw and instance.master_id:
        master = type(instance.master).objects.filter(pk=instance.master_id).first()
        if master:
            _reindex(master)


def _on_delete(sender, instance, **kwargs):
    from .index import remove_object

    remove_object(instance)


def _on_tags(sender, instance, action, reverse=False, **kwargs):
    if action in {"post_add", "post_remove", "post_clear"} and not reverse:
        _reindex(instance)


def _on_achievement(sender, instance, raw=False, **kwargs):
    if raw:
        return
    master = getattr(instance, "master", None)
    achievement = master if master is not None else instance
    try:
        experience = achievement.experience
    except Exception:
        return
    if experience is not None:
        _reindex(experience)


def connect():
    from apps.cv.models import Achievement

    for kind in KINDS.values():
        model = kind.model
        uid = f"search-{kind.key}"
        post_save.connect(_on_save, sender=model, dispatch_uid=uid)
        post_delete.connect(_on_delete, sender=model, dispatch_uid=uid)
        post_save.connect(
            _on_translation_save, sender=model._parler_meta.root_model, dispatch_uid=f"{uid}-tr"
        )
        m2m_changed.connect(_on_tags, sender=model.tags.through, dispatch_uid=f"{uid}-tags")
    post_save.connect(_on_achievement, sender=Achievement, dispatch_uid="search-ach")
    post_save.connect(
        _on_achievement, sender=Achievement._parler_meta.root_model, dispatch_uid="search-ach-tr"
    )
    post_delete.connect(_on_achievement, sender=Achievement, dispatch_uid="search-ach-del")
