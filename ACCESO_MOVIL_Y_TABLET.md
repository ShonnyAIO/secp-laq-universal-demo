# Acceso desde Android, iPhone, iPad y tabletas

La versión v0.3 es una aplicación web Streamlit. La forma recomendada de uso móvil es alojarla en una computadora o servidor de la organización y acceder desde el navegador.

1. En el servidor, ejecute el script MODO RED LOCAL.
2. Obtenga la dirección IP del servidor.
3. En el dispositivo conectado a la misma red, abra `http://IP:8501`.
4. En Android/Chrome o iOS/Safari puede usar “Añadir a pantalla de inicio”.

Advertencias:
- No exponga el puerto 8501 directamente a Internet.
- El modo red local v0.3 no incluye autenticación empresarial.
- Para producción se recomienda proxy HTTPS, inicio de sesión, roles, firewall, copias de seguridad y servidor administrado.
- La instalación nativa en Android/iOS no está incluida; una versión futura puede empaquetarse como PWA o aplicación móvil conectada al mismo backend.
