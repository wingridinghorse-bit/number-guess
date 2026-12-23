# Number Guess: Python template. Standard library only, nothing to install.
# Official base image, pinned by digest so every build starts from the same bytes.
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py .
COPY public ./public

# Run as a normal user, never root.
RUN useradd --create-home --uid 10001 app
USER app

# The platform sets PORT; 8080 is the default when it does not.
EXPOSE 8080
CMD ["python", "app.py"]
