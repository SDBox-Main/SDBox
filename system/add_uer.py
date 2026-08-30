"""Compatibility entry point for the originally requested misspelling."""

try:
    from .add_user import main
except ImportError:
    from add_user import main


if __name__ == "__main__":
    main()
