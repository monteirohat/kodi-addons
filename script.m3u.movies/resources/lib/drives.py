"""Whether a download folder can take files now. The drive that holds it may be unplugged, or failing.

On LibreELEC and other Linux systems, drives mount in folders of a media folder, as /var/media/HD. Without its drive,
such a folder is in the memory or on the card of the device, which a download would fill. So a folder there counts only
while its drive is mounted. Free of Kodi imports.
"""

import os

# Folders where drives mount: /var/media/HD on LibreELEC, /media/HD or /media/<user>/HD and /run/media/<user>/HD on
# other Linux systems, /Volumes/HD on macOS.
MEDIA_FOLDERS = ("/var/media", "/media", "/run/media", "/Volumes")


def mounted(path):
    """False when path is in a media folder and no drive is mounted on its way, as /var/media/HD/Movies without the
    drive HD. True for any other path."""
    path = os.path.realpath(path)
    for media in MEDIA_FOLDERS:
        if path.startswith(media + os.sep):
            parts = path[len(media) + 1:].split(os.sep)
            # The drive is the first folder of the media folder, or the second one under a user name.
            return any(os.path.ismount(os.path.join(media, *parts[:depth])) for depth in (1, 2) if len(parts) >= depth)
    return True


def available(folder):
    """Whether a download folder exists, can be written, and is on a mounted drive. A network folder, as smb://,
    counts as available, since its state cannot be told here."""
    if "://" in folder:
        return True
    return os.path.isdir(folder) and os.access(folder, os.W_OK) and mounted(folder)


def free_space(folder):
    """Free bytes in a local folder, or None for a network folder, whose space cannot be told here."""
    try:
        stats = os.statvfs(folder)
    except (OSError, AttributeError):
        return None
    return stats.f_bavail * stats.f_frsize
