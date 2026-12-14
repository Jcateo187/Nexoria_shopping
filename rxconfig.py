import os
import reflex as rx

api_url = os.getenv("API_URL")
deploy_url = os.getenv("DEPLOY_URL")
cors_env = os.getenv("CORS_ALLOWED_ORIGINS", "").strip()

if cors_env:
    cors_origins = [o.strip() for o in cors_env.split(",") if o.strip()]
else:
    cors_origins = [
        "https://nexoria-store.onrender.com",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    for extra in (deploy_url, api_url):
        if extra and extra.strip() and extra.strip() not in cors_origins:
            cors_origins.append(extra.strip())

config_kwargs: dict = {
    "app_name": "it_elective_project",
    "show_built_with_reflex": False,
    "cors_allowed_origins": cors_origins,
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

redis_url = os.getenv("REDIS_URL", "").strip()
if redis_url:
    config_kwargs["redis_url"] = redis_url

config = rx.Config(**config_kwargs)
