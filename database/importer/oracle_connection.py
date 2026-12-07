
import getpass
import oracledb


SCHEMA_USERNAME = "HOTEL_DDB"


def get_connection_config():
    """Read Oracle connection configuration."""

    print("\n" + "=" * 60)
    print("ORACLE CONNECTION CONFIGURATION")
    print("=" * 60)

    host = input(
        "Oracle host [localhost]: "
    ).strip() or "localhost"

    port = input(
        "Oracle port [1521]: "
    ).strip() or "1521"

    service_name = input(
        "Oracle service name: "
    ).strip()

    if not service_name:
        raise ValueError(
            "Oracle service name is required."
        )

    password = getpass.getpass(
        "HOTEL_DDB password: "
    )

    return {
        "user": SCHEMA_USERNAME,
        "password": password,
        "host": host,
        "port": int(port),
        "service_name": service_name
    }


def create_connection(config):
    """Create a connection to the local Oracle database."""

    dsn = oracledb.makedsn(
        config["host"],
        config["port"],
        service_name=config["service_name"]
    )

    connection = oracledb.connect(
        user=config["user"],
        password=config["password"],
        dsn=dsn
    )

    connection.autocommit = False

    return connection


def verify_connection(connection):
    """Verify connected schema and PDB."""

    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT USER,
                   SYS_CONTEXT(
                       'USERENV',
                       'CON_NAME'
                   )
            FROM dual
        """)

        username, pdb = cursor.fetchone()

    print(f"\nConnected user: {username}")
    print(f"Connected PDB: {pdb}")

    if username != SCHEMA_USERNAME:
        raise RuntimeError(
            "Invalid Oracle schema."
        )

    print("Oracle connection: PASS")


if __name__ == "__main__":

    config = get_connection_config()

    with create_connection(config) as connection:
        verify_connection(connection)
