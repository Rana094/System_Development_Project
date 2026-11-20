from . import create_app


def main():
    from waitress import serve
    app = create_app()
    settings = app.config['MONITORING_SETTINGS']
    runtime=app.extensions['live_runtime']
    runtime.start()
    print(f'Monitoring Lab: http://{settings.bind}:{settings.port} ({settings.mode}; live polling {"enabled" if runtime.enabled else "disabled"})', flush=True)
    try:
        serve(app, host=settings.bind, port=settings.port, threads=4,
              max_request_body_size=64 * 1024, clear_untrusted_proxy_headers=True)
    finally:runtime.close()


if __name__ == '__main__':
    main()
