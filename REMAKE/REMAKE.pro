TEMPLATE = subdirs
CONFIG += ordered

SUBDIRS += \
    core \
    app \
    tests

core.file = core/core.pro
app.file = app/app.pro
tests.file = tests/tests.pro

app.depends = core
tests.depends = core
