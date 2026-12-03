import os
import reflex as rx

api_url = os.getenv("API_URL")
deploy_url = os.getenv("DEPLOY_URL")

config_kwargs: dict = {
    "app_name": "it_elective_project",
    "show_built_with_reflex": False,
    "cors_allowed_origins": ["*"],
    "plugins": [
        rx.plugins.SitemapPlugin(),
        rx.plugins.RadixThemesPlugin(
            theme=rx.theme(
                appearance="dark",
                has_background=True,
                radius="large",
                accent_color="indigo",
                gray_color="slate",
            )
        ),
    ],
}

if api_url:
    config_kwargs["api_url"] = api_url
if deploy_url:
    config_kwargs["deploy_url"] = deploy_url

config = rx.Config(**config_kwargs)
