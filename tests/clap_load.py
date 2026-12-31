"""Load the installed CLAP and verify the host can discover its descriptor."""
import ctypes as c
import os
import sys


class Entry(c.Structure):
    _fields_ = [('version', c.c_uint32 * 3),
                ('init', c.CFUNCTYPE(c.c_bool, c.c_char_p)),
                ('deinit', c.CFUNCTYPE(None)),
                ('factory', c.CFUNCTYPE(c.c_void_p, c.c_char_p))]


class Descriptor(c.Structure):
    _fields_ = [('version', c.c_uint32 * 3), ('id', c.c_char_p), ('name', c.c_char_p)]


class Factory(c.Structure):
    _fields_ = [('count', c.CFUNCTYPE(c.c_uint32, c.c_void_p)),
                ('descriptor', c.CFUNCTYPE(c.POINTER(Descriptor), c.c_void_p, c.c_uint32))]


lib = c.CDLL(sys.argv[1])
entry = Entry.in_dll(lib, 'clap_entry')
assert entry.init(os.fsencode(sys.argv[1]))
try:
    ptr = entry.factory(b'clap.plugin-factory')
    assert ptr
    factory = Factory.from_address(ptr)
    assert factory.count(ptr) == 1
    plugin = factory.descriptor(ptr, 0).contents
    assert plugin.id == b'local.clean-voice.df3' and plugin.name == b'Clean Voice'
    print('CLAP:', plugin.name, plugin.id)
finally:
    entry.deinit()
