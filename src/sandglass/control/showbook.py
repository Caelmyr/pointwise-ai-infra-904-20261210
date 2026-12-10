from ..cartridge import PrintCounter
from ..projector import ProjectionBooth
from ..shelf import Refusal, integer, slug
from .steps import annotate, coverage, follow_card, guide, next_expected, rehearsal_script, room_time, scheduled, shifted, visible_notes

AREA = 'programmes'


class ShowBook:
    def __init__(self, shelf):
        self.shelf = shelf
        self.press = PrintCounter(shelf)
        self.booth = ProjectionBooth(shelf)

    def organize(self, raw):
        requested = scheduled(raw)
        card = self.press.inspect(requested['exhibit'])
        plan = follow_card(requested, card)
        return self.shelf.immutable(AREA, plan['name'], plan)

    def planned(self, name):
        return self.shelf.read(AREA, slug(name))

    def cue_sheet(self, name, minute):
        return guide(self.planned(name), minute)

    def _active(self, plan):
        state = self.booth.panel(plan['screen'])
        if state['mounted'] is None or state['mounted']['sha256'] != plan['card_sha256']:
            raise Refusal('mounted', 'programme card is not loaded on its planned screen')
        return state

    def rehearse(self, name):
        plan = self.planned(name)
        state = self.booth.mount(plan['screen'], plan['exhibit'])
        return {'programme': name, 'card': plan['card'], 'screen_state': state, **room_time(plan)}

    def cue(self, name, minute):
        plan = self.planned(name)
        state = self._active(plan)
        minute = integer(minute, 0, 1440)
        offset = state['next']
        if offset < len(plan['stops']) and minute < plan['stops'][offset]['minute']:
            return {'state': 'before-cue', 'minute': minute, 'next': plan['stops'][offset]}
        result = self.booth.advance(plan['screen'])
        return {'programme': name, 'minute': minute, **result}

    def summary(self, name):
        plan = self.planned(name)
        state = self.booth.panel(plan['screen'])
        if state['mounted'] and state['mounted']['sha256'] == plan['card_sha256']:
            pending = max(0, len(plan['stops']) - state['next'])
        else:
            pending = len(plan['stops'])
        return {'name': name, 'screen': plan['screen'], 'pending': pending, 'card': plan['card'], **room_time(plan)}

    def witnessed(self, name, after, limit):
        plan = self.planned(name)
        history = self.booth.history(plan['screen'], after, limit)
        return {'programme': name, 'entries': annotate(plan, history['entries']), 'next': history['next']}

    def calendar(self, screen):
        self.press.display(screen)
        slots = [self.planned(name) for name in self.shelf.names(AREA)]
        return sorted([{'programme': plan['name'], 'exhibit': plan['exhibit'], **room_time(plan)}
                       for plan in slots if plan['screen'] == screen], key=lambda row: (row['first_minute'], row['programme']))

    def programming_window(self, name, lower, upper):
        return {'programme': name, 'stops': visible_notes(self.planned(name), lower, upper)}

    def reschedule(self, name, new_name, start):
        earlier = self.planned(name)
        plan = shifted(earlier, new_name, start)
        return self.organize(plan)

    def script(self, name):
        return {'programme': name, 'text': rehearsal_script(self.planned(name))}

    def screen_gaps(self, name):
        plan = self.planned(name)
        timepoints = [stop['minute'] for stop in plan['stops']]
        waits = [{'frame': plan['stops'][index]['frame'], 'wait': current - prior}
                 for index, (prior, current) in enumerate(zip(timepoints, timepoints[1:]), 1)]
        return {'programme': name, 'gaps': waits, 'longest': max((row['wait'] for row in waits), default=0)}

    def status_at_lamp(self, name):
        plan = self.planned(name)
        active = self._active(plan)
        evidence = self.booth.cycle_entries(plan['screen'], active['cycle'])
        return {'programme': name, 'next_expected': next_expected(plan, active),
                'shows': coverage(plan, evidence, active['cycle'])}

    def preview_stop(self, name, number):
        plan = self.planned(name)
        position = integer(number, 1, len(plan['stops'])) - 1
        return {'programme': name, 'stop': plan['stops'][position],
                'frame': self.press.film_cell(plan['exhibit'], number)}
