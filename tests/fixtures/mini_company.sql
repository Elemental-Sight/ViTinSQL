-- Tiny database used by the quick eval (built into a temp .sqlite at test time).
CREATE TABLE department (id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT);
CREATE TABLE employee (
    id INTEGER PRIMARY KEY,
    name TEXT,
    salary REAL,
    dept_id INTEGER,
    hired TEXT,
    FOREIGN KEY (dept_id) REFERENCES department(id)
);
CREATE TABLE project (
    id INTEGER PRIMARY KEY,
    name TEXT,
    dept_id INTEGER,
    budget REAL,
    FOREIGN KEY (dept_id) REFERENCES department(id)
);
CREATE TABLE assignment (
    emp_id INTEGER,
    project_id INTEGER,
    hours INTEGER,
    PRIMARY KEY (emp_id, project_id),
    FOREIGN KEY (emp_id) REFERENCES employee(id),
    FOREIGN KEY (project_id) REFERENCES project(id)
);

INSERT INTO department VALUES
    (1, 'Kinh doanh', 'Hà Nội'), (2, 'Kỹ thuật', 'TP HCM'), (3, 'Nhân sự', 'Đà Nẵng');
INSERT INTO employee VALUES
    (1, 'An', 1000.5, 1, '2020-01-10'),
    (2, 'Bình', 2000, 1, '2021-03-05'),
    (3, 'Chi', NULL, 2, '2019-07-20'),
    (4, 'Dũng', 1500, 2, '2022-11-01'),
    (5, 'Hà', 3000, 2, '2018-05-15'),
    (6, 'Lan', 1200, 3, '2023-02-28');
INSERT INTO project VALUES
    (1, 'Web', 2, 5000), (2, 'Bán lẻ', 1, 3000), (3, 'Tuyển dụng', 3, 800);
INSERT INTO assignment VALUES
    (1, 2, 10), (2, 2, 20), (4, 1, 15), (5, 1, 30), (3, 1, 5), (6, 3, 8);
