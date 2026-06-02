from .chapter_splitter import ChapterSplitter
from .hook_injector import HookInjector
from .shot_planner import ShotPlanner

PASSES_MVP = [ChapterSplitter(), HookInjector(), ShotPlanner()]
PASSES_MINIMAL = [ChapterSplitter()]
