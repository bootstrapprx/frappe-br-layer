import frappe


def execute():
    if frappe.db.db_type != "mariadb":
        return
    # Private, site-local. No generic DocType REST access or edits.
    frappe.db.sql_ddl("""CREATE TABLE IF NOT EXISTS g1_journal (
        seq BIGINT AUTO_INCREMENT PRIMARY KEY,
        issuer VARBINARY(140) NOT NULL, operation VARBINARY(140) NOT NULL,
        command_json LONGTEXT NOT NULL, result_json LONGTEXT NOT NULL,
        UNIQUE KEY receipt(issuer,operation)
    ) ENGINE=InnoDB""")
    frappe.db.sql_ddl("""CREATE TABLE IF NOT EXISTS g1_outbox (
        seq BIGINT PRIMARY KEY, attempts INT NOT NULL DEFAULT 0,
        acknowledged DATETIME(6), FOREIGN KEY(seq) REFERENCES g1_journal(seq)
    ) ENGINE=InnoDB""")
    frappe.db.sql_ddl("""CREATE TABLE IF NOT EXISTS g1_mutex (
        id INT PRIMARY KEY
    ) ENGINE=InnoDB""")
    frappe.db.sql("INSERT IGNORE INTO g1_mutex VALUES(1)")
