"""The click that every system plays when a command fires by itself or a click is made: a short wave file, made here."""
import os
import struct
import wave


def click_wave(path, rate=22050):
    """A short, soft click: a tone that dies away in a few hundredths of a second."""
    frames = bytearray()

    for index in range(int(rate * 0.06)):
        level = int(9000 * (1 - index / (rate * 0.06)) ** 3 * (1 if (index * 1300 // rate) % 2 == 0 else -1))

        frames += struct.pack("<h", level)

    os.makedirs(os.path.dirname(path), exist_ok=True)

    with wave.open(path, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(rate)
        sound.writeframes(bytes(frames))
