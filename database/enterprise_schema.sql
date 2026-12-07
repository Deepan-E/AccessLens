-- Simulated Enterprise Environment (fictional organisation)
-- Holds employees, RBAC data, organisational policies, business tasks and dependencies.

DROP DATABASE IF EXISTS enterprise_db;
CREATE DATABASE enterprise_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE enterprise_db;

CREATE TABLE departments (
    department_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE employees (
    employee_id INT AUTO_INCREMENT PRIMARY KEY,
    emp_code VARCHAR(20) NOT NULL UNIQUE,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    department_id INT NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    status ENUM('active','disabled') NOT NULL DEFAULT 'active',
    max_open_tasks INT NOT NULL DEFAULT 6,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (department_id) REFERENCES departments(department_id)
);

CREATE TABLE roles (
    role_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(80) NOT NULL UNIQUE,
    description VARCHAR(255)
);

CREATE TABLE permissions (
    permission_id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(80) NOT NULL UNIQUE,
    description VARCHAR(255)
);

-- Role -> permission mapping
CREATE TABLE role_permissions (
    role_id INT NOT NULL,
    permission_id INT NOT NULL,
    PRIMARY KEY (role_id, permission_id),
    FOREIGN KEY (role_id) REFERENCES roles(role_id) ON DELETE CASCADE,
    FOREIGN KEY (permission_id) REFERENCES permissions(permission_id) ON DELETE CASCADE
);

-- Employee -> role mapping (expires_at supports temporary access)
CREATE TABLE employee_roles (
    employee_id INT NOT NULL,
    role_id INT NOT NULL,
    expires_at DATETIME NULL,
    PRIMARY KEY (employee_id, role_id),
    FOREIGN KEY (employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE,
    FOREIGN KEY (role_id) REFERENCES roles(role_id) ON DELETE CASCADE
);

-- Direct permission grants (outside of roles)
CREATE TABLE employee_permissions (
    employee_id INT NOT NULL,
    permission_id INT NOT NULL,
    expires_at DATETIME NULL,
    PRIMARY KEY (employee_id, permission_id),
    FOREIGN KEY (employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE,
    FOREIGN KEY (permission_id) REFERENCES permissions(permission_id) ON DELETE CASCADE
);

-- POLICY: which permissions a department's employees may hold.
-- Anything held outside this list is flagged as unauthorised access.
CREATE TABLE department_allowed_permissions (
    department_id INT NOT NULL,
    permission_id INT NOT NULL,
    PRIMARY KEY (department_id, permission_id),
    FOREIGN KEY (department_id) REFERENCES departments(department_id) ON DELETE CASCADE,
    FOREIGN KEY (permission_id) REFERENCES permissions(permission_id) ON DELETE CASCADE
);

-- POLICY: separation of duties. One person must not hold both permissions.
CREATE TABLE sod_rules (
    rule_id INT AUTO_INCREMENT PRIMARY KEY,
    permission_a_id INT NOT NULL,
    permission_b_id INT NOT NULL,
    description VARCHAR(255) NOT NULL,
    UNIQUE (permission_a_id, permission_b_id),
    CHECK (permission_a_id < permission_b_id),
    FOREIGN KEY (permission_a_id) REFERENCES permissions(permission_id) ON DELETE CASCADE,
    FOREIGN KEY (permission_b_id) REFERENCES permissions(permission_id) ON DELETE CASCADE
);

CREATE TABLE business_processes (
    process_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL UNIQUE,
    owner_department_id INT NOT NULL,
    description VARCHAR(255),
    FOREIGN KEY (owner_department_id) REFERENCES departments(department_id)
);

-- Whether a task is "blocked" is NOT stored: it is computed by checking if the
-- owner currently holds required_permission_id.
CREATE TABLE tasks (
    task_id INT AUTO_INCREMENT PRIMARY KEY,
    task_code VARCHAR(30) NOT NULL UNIQUE,
    process_id INT NOT NULL,
    title VARCHAR(160) NOT NULL,
    required_permission_id INT NOT NULL,
    owner_id INT NULL,
    status ENUM('pending','in_progress','completed') NOT NULL DEFAULT 'pending',
    priority ENUM('low','medium','high','critical') NOT NULL DEFAULT 'medium',
    deadline DATETIME NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (process_id) REFERENCES business_processes(process_id),
    FOREIGN KEY (required_permission_id) REFERENCES permissions(permission_id),
    FOREIGN KEY (owner_id) REFERENCES employees(employee_id)
);

-- Directed edge: prerequisite_task -> dependent_task
-- (the dependent task cannot proceed until the prerequisite is completed)
CREATE TABLE task_dependencies (
    prerequisite_task_id INT NOT NULL,
    dependent_task_id INT NOT NULL,
    PRIMARY KEY (prerequisite_task_id, dependent_task_id),
    CHECK (prerequisite_task_id <> dependent_task_id),
    FOREIGN KEY (prerequisite_task_id) REFERENCES tasks(task_id) ON DELETE CASCADE,
    FOREIGN KEY (dependent_task_id) REFERENCES tasks(task_id) ON DELETE CASCADE
);
