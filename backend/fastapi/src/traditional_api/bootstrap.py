"""Public traditional integration contract."""  # Runtime imports this facade only.
from traditional_api.app import close_resources, create_app, lifespan, register_routes  # Keep implementation imports private to the owning team.
__all__: list[str] = ["create_app", "lifespan", "register_routes", "close_resources", "preflight"]  # Declare the supported composition interface.


def preflight() -> None:  # Expose read-only startup validation without leaking service implementations.
    from traditional_services.prerequisites import validate_business_schema  # Let this team own its database prerequisites.
    from traditional_database.connection import close_database_pools  # Keep inspection pools out of a reload parent.
    try:  # Validate without changing the shared schema.
        validate_business_schema()  # Reject missing transactional guards before serving requests.
    finally:  # The application lifespan owns later connections.
        close_database_pools()  # Release only this package's preflight pools.
