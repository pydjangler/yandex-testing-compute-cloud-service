import pytest


@pytest.fixture
def payload():
    return dict(userId="user-1", instanceType="small", zone="zone-a",
                durationHours=60, osImageId="os-1")
