import tkinter


class PhotoImage(tkinter.PhotoImage):
    def __init__(self, image=None, size=None, **options):
        if image is None and options.get("file"):
            super().__init__(file=options["file"])
        else:
            super().__init__(surface=image.surface)
