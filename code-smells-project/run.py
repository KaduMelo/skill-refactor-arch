"""Entry point.

Separado da factory: `create_app()` monta a aplicação e este arquivo apenas a
sobe. Assim os testes constroem o app sem abrir socket.
"""
from src.app import create_app
from src.config.settings import load_settings

settings = load_settings()
app = create_app(settings)

if __name__ == "__main__":
    app.run(host=settings.host, port=settings.port, debug=settings.debug)
