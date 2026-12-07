-- AccessLens Engine database.
-- Logically separate from enterprise_db: it stores *references* (plain integer IDs)
-- to enterprise records, never foreign keys across databases.

DROP DATABASE IF EXISTS accesslens_db;
CREATE DATABASE accesslens_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE accesslens_db;

CREATE TABLE change_requests (
    change_id INT AUTO_INCREMENT PRIMARY KEY,
    change_type ENUM('transfer','offboarding','temporary_expiry',
                     'role_modification','compromise') NOT NULL,
    title VARCHAR(160) NOT NULL,
    justification TEXT,
    target_employee_id INT NULL,
    target_role_id INT NULL,
    is_emergency BOOLEAN NOT NULL DEFAULT FALSE,
    status ENUM('draft','analyzed','approved','rejected',
                'implemented','verified','failed') NOT NULL DEFAULT 'draft',
    created_by INT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

CREATE TABLE change_operations (
    operation_id INT AUTO_INCREMENT PRIMARY KEY,
    change_id INT NOT NULL,
    sequence_no INT NOT NULL,
    op_type ENUM('add_permission','remove_permission','add_role','remove_role',
                 'change_department','disable_account',
                 'add_role_permission','remove_role_permission') NOT NULL,
    employee_id INT NULL,
    role_id INT NULL,
    permission_id INT NULL,
    department_id INT NULL,
    FOREIGN KEY (change_id) REFERENCES change_requests(change_id) ON DELETE CASCADE
);

CREATE TABLE analysis_findings (
    finding_id INT AUTO_INCREMENT PRIMARY KEY,
    change_id INT NOT NULL,
    category ENUM('unauthorized_access','excessive_privilege','retained_permission',
                  'missing_permission','sod_violation') NOT NULL,
    severity ENUM('low','medium','high','critical') NOT NULL,
    employee_id INT NULL,
    permission_id INT NULL,
    explanation TEXT NOT NULL,
    recommendation TEXT NOT NULL,
    FOREIGN KEY (change_id) REFERENCES change_requests(change_id) ON DELETE CASCADE
);

CREATE TABLE impacted_tasks (
    impact_id INT AUTO_INCREMENT PRIMARY KEY,
    change_id INT NOT NULL,
    task_id INT NOT NULL,
    impact_type ENUM('direct','indirect','already_blocked') NOT NULL,
    depth INT NOT NULL DEFAULT 0,
    dependency_path JSON NULL,
    explanation TEXT,
    FOREIGN KEY (change_id) REFERENCES change_requests(change_id) ON DELETE CASCADE
);

CREATE TABLE handover_recommendations (
    recommendation_id INT AUTO_INCREMENT PRIMARY KEY,
    change_id INT NOT NULL,
    task_id INT NOT NULL,
    candidate_employee_id INT NULL,
    rank_no INT NULL,
    score DECIMAL(6,2) NULL,
    needs_admin_intervention BOOLEAN NOT NULL DEFAULT FALSE,
    explanation TEXT,
    FOREIGN KEY (change_id) REFERENCES change_requests(change_id) ON DELETE CASCADE
);

CREATE TABLE verification_results (
    verification_id INT AUTO_INCREMENT PRIMARY KEY,
    change_id INT NOT NULL,
    check_name VARCHAR(200) NOT NULL,
    expected VARCHAR(100) NOT NULL,
    actual VARCHAR(100) NOT NULL,
    passed BOOLEAN NOT NULL,
    executed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (change_id) REFERENCES change_requests(change_id) ON DELETE CASCADE
);

CREATE TABLE audit_log (
    audit_id INT AUTO_INCREMENT PRIMARY KEY,
    change_id INT NULL,
    actor_employee_id INT NULL,
    action VARCHAR(80) NOT NULL,
    details JSON NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
