DROP DATABASE IF EXISTS rms_db;
CREATE DATABASE rms_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE rms_db;

CREATE TABLE roles (
    role_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE,
    email VARCHAR(150) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role_id INT NOT NULL,
    status ENUM('Active','Inactive','Suspended') NOT NULL DEFAULT 'Active',
    is_locked TINYINT(1) NOT NULL DEFAULT 0,
    locked_until DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NULL,
    FOREIGN KEY (role_id) REFERENCES roles(role_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE admins (
    admin_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    employee_id VARCHAR(50) NOT NULL,
    department VARCHAR(100) NOT NULL,
    is_super_admin TINYINT(1) NOT NULL DEFAULT 0,
    created_by INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE examiners (
    examiner_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    department VARCHAR(100) NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE lecturers (
    lecturer_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    department VARCHAR(100) NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE students (
    student_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    student_number VARCHAR(30) NOT NULL UNIQUE,
    first_name VARCHAR(80) NOT NULL,
    last_name VARCHAR(80) NOT NULL,
    programme VARCHAR(120) NOT NULL,
    year INT NOT NULL,
    enrollment_date DATE NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE academic_sessions (
    session_id INT AUTO_INCREMENT PRIMARY KEY,
    session_name VARCHAR(120) NOT NULL UNIQUE,
    active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE result_windows (
    window_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    status ENUM('Open','Closed') NOT NULL DEFAULT 'Open',
    created_by INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE courses (
    course_id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(60) NOT NULL UNIQUE,
    title VARCHAR(180) NOT NULL,
    lecturer_id INT NULL,
    academic_session VARCHAR(80) NOT NULL,
    semester ENUM('First','Second') NOT NULL,
    credit_unit INT NOT NULL,
    FOREIGN KEY (lecturer_id) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE results (
    result_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    course_id INT NOT NULL,
    lecturer_id INT NULL,
    window_id INT NOT NULL,
    score DECIMAL(5,2) NOT NULL,
    grade VARCHAR(5) NOT NULL,
    status ENUM('Pending','Approved','Locked','Published') NOT NULL DEFAULT 'Pending',
    approved_by INT NULL,
    approved_at DATETIME NULL,
    published_at DATETIME NULL,
    uploaded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NULL,
    is_locked TINYINT(1) NOT NULL DEFAULT 0,
    remarks VARCHAR(255) NULL,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (course_id) REFERENCES courses(course_id) ON DELETE CASCADE,
    FOREIGN KEY (lecturer_id) REFERENCES users(user_id) ON DELETE SET NULL,
    FOREIGN KEY (window_id) REFERENCES result_windows(window_id) ON DELETE CASCADE,
    FOREIGN KEY (approved_by) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE notifications (
    notification_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(140) NOT NULL,
    message TEXT NOT NULL,
    category VARCHAR(50) NOT NULL,
    is_read TINYINT(1) NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE login_attempts (
    attempt_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    username_attempt VARCHAR(80) NOT NULL,
    ip_address VARCHAR(45) NOT NULL,
    success TINYINT(1) NOT NULL,
    attempt_time DATETIME NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE security_logs (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    action VARCHAR(100) NOT NULL,
    target_table VARCHAR(100) NULL,
    target_id INT NULL,
    old_value TEXT NULL,
    new_value TEXT NULL,
    ip_address VARCHAR(45) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE result_change_log (
    change_id INT AUTO_INCREMENT PRIMARY KEY,
    result_id INT NULL,
    changed_by INT NULL,
    action_type VARCHAR(80) NOT NULL,
    old_value TEXT NULL,
    new_value TEXT NULL,
    ip_address VARCHAR(45) NOT NULL,
    reason VARCHAR(255) NULL,
    changed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (result_id) REFERENCES results(result_id) ON DELETE CASCADE,
    FOREIGN KEY (changed_by) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE otp_tokens (
    token_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    token VARCHAR(20) NOT NULL,
    expires_at DATETIME NOT NULL,
    used TINYINT(1) NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE password_history (
    history_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    changed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE active_sessions (
    session_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    session_key VARCHAR(128) NOT NULL UNIQUE,
    ip_address VARCHAR(45) NOT NULL,
    user_agent VARCHAR(255) NOT NULL,
    last_activity DATETIME NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at DATETIME NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE VIEW v_active_sessions AS
SELECT a.session_id, u.username, u.email, a.ip_address, a.user_agent, a.last_activity, a.expires_at
FROM active_sessions a
JOIN users u ON a.user_id = u.user_id;

CREATE VIEW v_login_analytics AS
SELECT DATE(attempt_time) AS date, SUM(success = 1) AS successes, SUM(success = 0) AS failures
FROM login_attempts
GROUP BY DATE(attempt_time);

DELIMITER $$
CREATE TRIGGER after_results_update
AFTER UPDATE ON results
FOR EACH ROW
BEGIN
    INSERT INTO result_change_log (result_id, changed_by, action_type, old_value, new_value, ip_address, reason, changed_at)
    VALUES (OLD.result_id, IFNULL(NEW.approved_by, NEW.lecturer_id), 'UPDATE', CONCAT('score=', OLD.score, ',status=', OLD.status), CONCAT('score=', NEW.score, ',status=', NEW.status), 'system', 'Result updated', NOW());
    INSERT INTO security_logs (user_id, action, target_table, target_id, old_value, new_value, ip_address, created_at)
    VALUES (IFNULL(NEW.approved_by, NEW.lecturer_id), 'result_updated', 'results', OLD.result_id, CONCAT('score=', OLD.score, ',status=', OLD.status), CONCAT('score=', NEW.score, ',status=', NEW.status), 'system', NOW());
END$$

CREATE TRIGGER after_results_delete
AFTER DELETE ON results
FOR EACH ROW
BEGIN
    INSERT INTO result_change_log (result_id, changed_by, action_type, old_value, new_value, ip_address, reason, changed_at)
    VALUES (OLD.result_id, OLD.lecturer_id, 'DELETE', CONCAT('score=', OLD.score, ',status=', OLD.status), NULL, 'system', 'Result deleted', NOW());
    INSERT INTO security_logs (user_id, action, target_table, target_id, old_value, new_value, ip_address, created_at)
    VALUES (OLD.lecturer_id, 'result_deleted', 'results', OLD.result_id, CONCAT('score=', OLD.score, ',status=', OLD.status), NULL, 'system', NOW());
END$$

CREATE TRIGGER after_login_attempt_insert
AFTER INSERT ON login_attempts
FOR EACH ROW
BEGIN
    IF NEW.success = 0 THEN
        INSERT INTO security_logs (user_id, action, target_table, target_id, old_value, new_value, ip_address, created_at)
        VALUES (NEW.user_id, 'failed_login', 'users', NEW.user_id, NULL, NEW.username_attempt, NEW.ip_address, NOW());
    ELSE
        INSERT INTO security_logs (user_id, action, target_table, target_id, old_value, new_value, ip_address, created_at)
        VALUES (NEW.user_id, 'successful_login', 'users', NEW.user_id, NULL, NEW.username_attempt, NEW.ip_address, NOW());
    END IF;
END$$
DELIMITER ;

INSERT INTO roles (name) VALUES ('Administrator'), ('Examiner'), ('Lecturer'), ('Student');

INSERT INTO users (username, email, password_hash, role_id, status, created_at) VALUES
('admin', 'xanderzedcus@gmail.com', '$2b$12$8kCFsSlhw6WW89H4P2lekeOgHwF3MiFzRnP/Tvj1gOLoZFc4hK1EG', 1, 'Active', NOW()),
('examiner1', 'xanderzedcus@gmail.com', '$2b$12$NQ3CbZn76ANTgCeL67Ibeur0RnIRraNxW8gBRrKhvF8zCgKborDZ6', 2, 'Active', NOW()),
('lecturer1', 'xanderzedcus@gmail.com', '$2b$12$e1DZgUUPvZ/dYZv.6GqsbeK9SJOf.F9DjjoEekQW8SIy/thrRp3Pi', 3, 'Active', NOW()),
('student1', 'xanderzedcus@gmail.com', '$2b$12$CZT6yHPq1NZf6/CFa/JpMeumZ80bkWnHnEc3NUr93169lWLyeHW9a', 4, 'Active', NOW());

INSERT INTO admins (user_id, employee_id, department, is_super_admin, created_by, created_at) VALUES (1, 'ADM001', 'IT Security', 1, NULL, NOW());
INSERT INTO examiners (user_id, department) VALUES (2, 'Exams Office');
INSERT INTO lecturers (user_id, department) VALUES (3, 'Computer Science');
INSERT INTO students (user_id, student_number, first_name, last_name, programme, year, enrollment_date) VALUES (4, 'STU2026001', 'Jane', 'Doe', 'Cybersecurity', 2, '2024-09-01');

INSERT INTO academic_sessions (session_name, active) VALUES ('2025/2026', 1);

INSERT INTO result_windows (name, start_date, end_date, status, created_by) VALUES ('First Semester 2026', '2026-01-10', '2026-02-28', 'Open', 2);

INSERT INTO courses (code, title, lecturer_id, academic_session, semester, credit_unit) VALUES ('CS101', 'Information Security Fundamentals', 3, '2025/2026', 'First', 3);

INSERT INTO notifications (user_id, title, message, category) VALUES
(1, 'Welcome Administrator', 'Your admin portal is ready for management.', 'system'),
(2, 'Examiner Access', 'Review pending results and approve submissions.', 'system'),
(3, 'Lecturer Upload', 'Upload results when a submission window is open.', 'system'),
(4, 'Student Results', 'Login to view your current academic results.', 'system');

INSERT INTO password_history (user_id, password_hash) SELECT user_id, password_hash FROM users;

INSERT INTO active_sessions (user_id, session_key, ip_address, user_agent, last_activity, created_at, expires_at)
VALUES (1, 'seed-session-1', '127.0.0.1', 'seed-agent', NOW(), NOW(), DATE_ADD(NOW(), INTERVAL 30 MINUTE));
