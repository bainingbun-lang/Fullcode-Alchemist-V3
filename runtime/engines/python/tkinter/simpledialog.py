def askstring(title, prompt, **options):
    return options.get("initialvalue")


def askinteger(title, prompt, **options):
    return options.get("initialvalue", options.get("minvalue"))


askfloat = askinteger
