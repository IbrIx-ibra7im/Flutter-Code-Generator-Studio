from core import licensing, project_manager as pm
from core.i18n import tr
from core.settings import Settings
from core.studio_state import StudioState


class Ctx:
    """State shared by every page."""

    def __init__(self):
        self.settings = Settings.load()
        self.settings.auto_detect()
        self.settings.save()
        self.projects = pm.load()
        self.studio = StudioState.load()
        self.license = licensing.ensure_trial_or_load(multi_hwid=self.settings.hwid_multi_id)
        self.codegen_locked = False
        self.update = None          # UpdateInfo or None
        self.window = None          # set by MainWindow
        self.workers = []           # keep QThread objects alive

    def t(self, key, **kw):
        return tr(self.settings.language, key, **kw)

    @property
    def rtl(self):
        return self.settings.language == "ar"

    def refresh_projects(self):
        self.projects = pm.load()
        if self.window:
            self.window.projects_changed()

    def refresh_studio(self):
        self.studio.save()
        if self.window:
            self.window.studio_changed()

    def save_settings(self, new):
        changed = (new.language != self.settings.language) or (new.theme != self.settings.theme)
        self.settings = new
        new.save()
        return changed

    def start(self, worker, on_progress=None, on_done=None, on_fail=None):
        self.workers.append(worker)

        def cleanup():
            if worker in self.workers:
                self.workers.remove(worker)

        if on_progress:
            worker.progress.connect(on_progress)
        if on_done:
            worker.done.connect(on_done)
        if on_fail:
            worker.failed.connect(on_fail)
        worker.finished.connect(cleanup)
        worker.start()
