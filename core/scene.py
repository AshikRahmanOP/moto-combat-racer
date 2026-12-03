"""Scene base class and a stack-based scene manager."""


class Scene:
    transparent = False      # True -> scene below is rendered first (pause overlay)

    def __init__(self, game):
        self.game = game

    def enter(self):
        pass

    def exit(self):
        pass

    def handle_event(self, event):
        pass

    def update(self, dt):
        pass

    def render(self, surface):
        pass


class SceneManager:
    def __init__(self):
        self.stack = []

    @property
    def top(self):
        return self.stack[-1] if self.stack else None

    def push(self, scene):
        self.stack.append(scene)
        scene.enter()

    def pop(self):
        if not self.stack:
            return None
        scene = self.stack.pop()
        scene.exit()
        return scene

    def replace(self, scene):
        self.pop()
        self.push(scene)

    def reset(self, scene):
        while self.stack:
            self.pop()
        self.push(scene)

    def handle_event(self, event):
        if self.top:
            self.top.handle_event(event)

    def update(self, dt):
        if self.top:
            self.top.update(dt)

    def render(self, surface):
        if not self.stack:
            return
        i = len(self.stack) - 1
        while i > 0 and self.stack[i].transparent:
            i -= 1
        for scene in self.stack[i:]:
            scene.render(surface)
