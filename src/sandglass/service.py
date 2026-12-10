from inspect import signature

from .archive import TapeCloset
from .cartridge import PrintCounter
from .control import ShowBook
from .editor import FrameDesk
from .projector import ProjectionBooth
from .shelf import Refusal, Shelf


WIRES = (
    (TapeCloset, 'import_tape', 'import'), (TapeCloset, 'preview', 'scan'), (TapeCloset, 'raw', 'raw'),
    (TapeCloset, 'marks', 'layers'), (TapeCloset, 'trace', 'trace'), (TapeCloset, 'delta', 'difference'),
    (TapeCloset, 'palette', 'palette'), (TapeCloset, 'storyboard', 'storyboard'), (TapeCloset, 'catalog', 'tapes'),
    (TapeCloset, 'command_slice', 'command'), (FrameDesk, 'file', 'edit'), (FrameDesk, 'from_tape', 'extract'),
    (FrameDesk, 'proof', 'proof'), (FrameDesk, 'changed_cells', 'changes'), (FrameDesk, 'inspect', 'edit-plan'),
    (FrameDesk, 'fork', 'rename'), (FrameDesk, 'frame', 'edit-frame'), (FrameDesk, 'roster', 'edits'),
    (PrintCounter, 'configure', 'screen'), (PrintCounter, 'display', 'screen-profile'), (PrintCounter, 'estimate', 'estimate'),
    (PrintCounter, 'issue', 'issue'), (PrintCounter, 'docket', 'docket'), (PrintCounter, 'catalog', 'cards'),
    (PrintCounter, 'screen_space', 'screen-space'), (PrintCounter, 'to_frames', 'card-frames'),
    (ProjectionBooth, 'mount', 'mount'), (ProjectionBooth, 'unmount', 'unmount'),
    (ProjectionBooth, 'advance', 'advance'), (ProjectionBooth, 'panel', 'panel'),
    (ProjectionBooth, 'history', 'history'), (ProjectionBooth, 'receipt', 'receipt'),
    (ProjectionBooth, 'remaining', 'remaining'), (ProjectionBooth, 'registers', 'registers'),
    (ProjectionBooth, 'cycle_report', 'cycle-report'),
    (ShowBook, 'organize', 'programme'), (ShowBook, 'cue_sheet', 'cue-sheet'),
    (ShowBook, 'rehearse', 'rehearse'), (ShowBook, 'cue', 'cue'), (ShowBook, 'summary', 'countdown'),
    (ShowBook, 'witnessed', 'witnessed'), (ShowBook, 'calendar', 'calendar'),
    (TapeCloset, 'repackage', 'repackage'), (TapeCloset, 'source_for_frame', 'frame-source'),
    (TapeCloset, 'grid_history', 'grid-history'), (TapeCloset, 'motion_log', 'motion-log'),
    (FrameDesk, 'join', 'join'), (FrameDesk, 'crop', 'crop'), (FrameDesk, 'color_mask', 'color-mask'),
    (FrameDesk, 'condense', 'condense'),
    (FrameDesk, 'lineage', 'lineage'), (PrintCounter, 'payload', 'card-payload'),
    (PrintCounter, 'fit', 'fit'), (PrintCounter, 'pixel_inventory', 'pixel-inventory'),
    (PrintCounter, 'headroom', 'headroom'), (ProjectionBooth, 'changed', 'screen-change'),
    (ProjectionBooth, 'text_log', 'print-log'), (ProjectionBooth, 'measure_light', 'photometer'),
    (ShowBook, 'programming_window', 'window'), (ShowBook, 'reschedule', 'reschedule'),
    (ShowBook, 'script', 'script'), (ShowBook, 'screen_gaps', 'screen-gaps'),
    (ShowBook, 'status_at_lamp', 'status-at-lamp'), (PrintCounter, 'film_cell', 'card-frame'),
    (TapeCloset, 'scanner_strip', 'scanner-strip'), (FrameDesk, 'repaint', 'repaint'),
    (ShowBook, 'preview_stop', 'preview-stop'), (FrameDesk, 'technical_plate', 'edit-plate'),
)
ACTIONS = {alias: (owner, method) for owner, method, alias in WIRES}


class Counter:
    def __init__(self, folder):
        self.shelf = Shelf(folder)

    def command(self, action, args):
        if not isinstance(action, str) or action not in ACTIONS:
            raise Refusal('action', 'operation is not available at this counter')
        if not isinstance(args, list):
            raise Refusal('arguments', 'arguments must be a JSON array')
        owner, method = ACTIONS[action]
        target = getattr(owner(self.shelf), method)
        try:
            signature(target).bind(*args)
        except TypeError as exc:
            raise Refusal('arguments', str(exc)) from exc
        with self.shelf.lock():
            return target(*args)
