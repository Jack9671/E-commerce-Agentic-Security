"""Public agent integration contract."""  # Runtime imports this facade only.
from agent_api.app import close_resources, create_app, lifespan, register_routes  # Keep implementation imports private to the owning team.
__all__: list[str] = ["create_app", "lifespan", "register_routes", "close_resources", "preflight"]  # Declare the supported composition interface.


def preflight() -> None:  # Expose agent startup validation through its public integration boundary.
    from agent_services.prerequisites import validate_business_schema  # Let the agent team own its schema prerequisites.
    from agent_database.connection import close_database_pools  # Keep inspection pools out of a reload parent.
    try:  # Inspect the selected shared schema without applying migrations.
        validate_business_schema()  # Require the existing identity and refund guards.
    finally:  # Accepted work will use resources owned by the actual server.
        close_database_pools()  # Release only the agent's preflight connections.
