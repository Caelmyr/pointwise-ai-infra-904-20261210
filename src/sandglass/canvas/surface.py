from ..language import GRIDS, WireError


class Table:
    def __init__(self):
        self.layers = {}
        self.frames = []
        self.names = set()
        self.active = None
        self.finished = False
        self.depositions = 0
        self.handlers = {'O': self.open_layer, 'D': self.scatter, 'C': self.close_layer,
                         'F': self.take_frame, 'R': self.erase_layer, 'S': self.seal}

    def apply(self, command):
        if self.finished:
            raise WireError(command.start, 'canvas was already sealed')
        return self.handlers[command.op](command)

    def open_layer(self, command):
        if self.active is not None:
            raise WireError(command.start, 'close the previous layer before opening another')
        layer = command.parameters['layer']
        if layer in self.layers:
            raise WireError(command.start, 'a closed layer cannot be reopened')
        self.layers[layer] = {'cells': [0] * GRIDS, 'origin': [command.start, command.stop], 'sources': [None] * GRIDS}
        self.active = layer
        self.depositions = 0

    def scatter(self, command):
        if self.active is None:
            raise WireError(command.start, 'deposition requires an open layer')
        row = self.layers[self.active]
        first = command.parameters['first']
        colors = command.parameters['colors']
        end = first + len(colors)
        row['cells'][first:end] = colors
        row['sources'][first:end] = [[command.start, command.stop] for _ in colors]
        self.depositions += 1

    def close_layer(self, command):
        if self.active is None or not self.depositions:
            raise WireError(command.start, 'a layer requires a deposition before closure')
        self.active = None

    def erase_layer(self, command):
        if self.active is not None:
            raise WireError(command.start, 'erasure requires every layer to be closed')
        layer = command.parameters['layer']
        if layer not in self.layers:
            raise WireError(command.start, 'erasure target is not a prepared layer')
        row = self.layers[layer]
        erased = []
        for index in command.parameters['grids']:
            if row['cells'][index]:
                row['cells'][index] = 0
                row['sources'][index] = None
                erased.append(index)
        return erased

    def take_frame(self, command):
        if self.active is not None or not self.layers:
            raise WireError(command.start, 'frames require a closed, prepared table')
        name = command.parameters['name']
        if name in self.names:
            raise WireError(command.start, 'frame names must be unique within a tape')
        if len(self.frames) == 128:
            raise WireError(command.start, 'tape has too many named frames')
        self.names.add(name)
        self.frames.append(self.picture(name, [command.start, command.stop]))

    def seal(self, command):
        if self.active is not None or not self.frames:
            raise WireError(command.start, 'seal requires a closed table and at least one frame')
        self.finished = True

    def picture(self, name, bounds):
        cells = [0] * GRIDS
        visible = [None] * GRIDS
        for layer, row in self.layers.items():
            for index, value in enumerate(row['cells']):
                if value:
                    cells[index] = value
                    visible[index] = {'layer': layer, 'source': row['sources'][index]}
        return {'name': name, 'cells': cells, 'visible': visible, 'source': bounds, 'number': len(self.frames) + 1}

    def summary(self):
        return {'frames': self.frames, 'layers': list(self.layers), 'closed': self.finished}
