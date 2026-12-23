import frappe


def execute():
    if frappe.db.db_type != "mariadb":
        return
    # Old rows have no destination. Do not retrospectively dispatch them.
    frappe.db.sql_ddl("""ALTER TABLE g1_outbox
      ADD COLUMN IF NOT EXISTS request_id VARBINARY(140),
      ADD COLUMN IF NOT EXISTS notice LONGTEXT,
      ADD COLUMN IF NOT EXISTS lease CHAR(36),
      ADD COLUMN IF NOT EXISTS lease_until DATETIME(6),
      ADD COLUMN IF NOT EXISTS quarantined DATETIME(6),
      ADD INDEX IF NOT EXISTS pending(request_id,acknowledged,seq)""")
    frappe.db.sql_ddl("""CREATE TABLE IF NOT EXISTS g1_redrive(
      id BIGINT AUTO_INCREMENT PRIMARY KEY, seq BIGINT NOT NULL, actor VARCHAR(140) NOT NULL,
      reason TEXT NOT NULL, recorded DATETIME(6) NOT NULL, FOREIGN KEY(seq) REFERENCES g1_outbox(seq)
    ) ENGINE=InnoDB""")
