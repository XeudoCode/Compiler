"""Diagnostics shared by semantic checks, USDA reading and layout."""


class SceneError(ValueError):
    def __init__(self, code, message, path="", field="", site=None):
        super().__init__(message)
        self.code = code
        self.path = str(path)
        self.field = field
        self.site = site
