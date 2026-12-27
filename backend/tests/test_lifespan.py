import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.app.main import app


def test_lifespan_initializes_database():
    with patch("backend.app.main.create_tables") as mock_create_tables:
        with TestClient(app) as client:
            response = client.get("/health")
            assert response.status_code == 200
            mock_create_tables.assert_called_once()
