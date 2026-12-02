import flet as ft

from desktop.app.training import build_training


async def main(page: ft.Page) -> None:
    await build_training(page)


if __name__ == "__main__":
    ft.run(main)
