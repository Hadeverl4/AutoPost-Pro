SELECT r.name, count(*) AS total FROM users u JOIN roles r ON r.id=u.role_id GROUP BY r.name ORDER BY r.name;
SELECT r.name, u.is_active FROM users u JOIN roles r ON r.id=u.role_id WHERE u.email='qa-admin-01@example.invalid';
