"""Drain saved merger events on webhook triggers and recovery ticks."""

from github_webhook import drain


if __name__ == '__main__':
    drain()
