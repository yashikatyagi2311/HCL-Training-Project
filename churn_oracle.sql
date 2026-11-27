-- =====================================================================
-- Bank Customer Churn Analysis  |  Oracle SQL scripts
-- Author: Yashika Tyagi (Roll No. 25003201001356)
-- =====================================================================

-- ---------- 1. DDL -----------------------------------------------------
CREATE TABLE age_band (
    band_label  VARCHAR2(10) PRIMARY KEY,
    age_from    NUMBER(3)    NOT NULL,
    age_to      NUMBER(3)    NOT NULL
);

INSERT INTO age_band VALUES ('18-29', 18, 29);
INSERT INTO age_band VALUES ('30-39', 30, 39);
INSERT INTO age_band VALUES ('40-49', 40, 49);
INSERT INTO age_band VALUES ('50-59', 50, 59);
INSERT INTO age_band VALUES ('60+',   60, 120);
COMMIT;

CREATE TABLE customers (
    customer_id       NUMBER(10)    PRIMARY KEY,
    surname           VARCHAR2(50),
    credit_score      NUMBER(3),
    geography         VARCHAR2(20)  NOT NULL,
    gender            VARCHAR2(10),
    age               NUMBER(3)     NOT NULL,
    tenure            NUMBER(2),
    balance           NUMBER(12,2),
    num_of_products   NUMBER(1),
    has_cr_card       NUMBER(1),
    is_active_member  NUMBER(1),
    estimated_salary  NUMBER(12,2),
    exited            NUMBER(1)     NOT NULL,
    zero_balance      NUMBER(1),
    CONSTRAINT ck_age    CHECK (age BETWEEN 18 AND 92),
    CONSTRAINT ck_exit   CHECK (exited IN (0,1)),
    CONSTRAINT ck_active CHECK (is_active_member IN (0,1))
);

-- ---------- 2. LOAD (SQL*Loader control file: churn_load.ctl) ----------
-- LOAD DATA
-- INFILE 'bank_churn_clean.csv'
-- INTO TABLE customers
-- FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
-- TRAILING NULLCOLS
-- (customer_id, surname, credit_score, geography, gender, age, tenure, balance,
--  num_of_products, has_cr_card, is_active_member, estimated_salary, exited,
--  zero_balance)
-- (Run:  sqlldr userid=<user>/<pwd> control=churn_load.ctl skip=1)
-- Alternative: Oracle SQL Developer > Import Data wizard.

-- ---------- 3. VIEWS ---------------------------------------------------
CREATE OR REPLACE VIEW v_customer_band AS
SELECT c.*, b.band_label AS age_band
FROM   customers c
JOIN   age_band  b ON c.age BETWEEN b.age_from AND b.age_to;

CREATE OR REPLACE VIEW v_churn_by_age AS
SELECT age_band,
       COUNT(*)                              AS customers,
       SUM(exited)                           AS churned,
       ROUND(100 * SUM(exited) / COUNT(*), 2) AS churn_rate_pct
FROM   v_customer_band
GROUP  BY age_band;

CREATE OR REPLACE VIEW v_churn_by_geography AS
SELECT geography,
       COUNT(*) AS customers,
       SUM(exited) AS churned,
       ROUND(100 * SUM(exited) / COUNT(*), 2) AS churn_rate_pct
FROM   customers
GROUP  BY geography;

CREATE OR REPLACE VIEW v_churn_by_products AS
SELECT num_of_products,
       COUNT(*) AS customers,
       SUM(exited) AS churned,
       ROUND(100 * SUM(exited) / COUNT(*), 2) AS churn_rate_pct
FROM   customers
GROUP  BY num_of_products;

-- ---------- 4. ANALYSIS QUERIES ----------------------------------------
-- Q1. Overall churn rate
SELECT COUNT(*) AS total_customers,
       SUM(exited) AS churned,
       ROUND(100 * AVG(exited), 2) AS churn_rate_pct
FROM   customers;

-- Q2. Churn rate by activity status
SELECT DECODE(is_active_member, 1, 'Active', 'Inactive') AS status,
       COUNT(*) AS customers,
       ROUND(100 * AVG(exited), 2) AS churn_rate_pct
FROM   customers
GROUP  BY is_active_member;

-- Q3. Window function: rank segments and compare with the overall rate
SELECT geography,
       churn_rate_pct,
       RANK() OVER (ORDER BY churn_rate_pct DESC)               AS risk_rank,
       ROUND(churn_rate_pct -
             AVG(churn_rate_pct) OVER (), 2)                    AS diff_from_avg_pts
FROM   v_churn_by_geography
WHERE  geography <> 'Unknown';

-- Q4. High-risk profile: Germany + age 50 and above + inactive
SELECT COUNT(*) AS customers,
       SUM(exited) AS churned,
       ROUND(100 * AVG(exited), 2) AS churn_rate_pct
FROM   customers
WHERE  geography = 'Germany' AND age >= 50 AND is_active_member = 0;

-- Q5. Churn rate by age band and number of products (cross-tab with CASE)
SELECT age_band,
       ROUND(100 * AVG(CASE WHEN num_of_products = 1 THEN exited END), 2) AS prod_1,
       ROUND(100 * AVG(CASE WHEN num_of_products = 2 THEN exited END), 2) AS prod_2,
       ROUND(100 * AVG(CASE WHEN num_of_products >= 3 THEN exited END), 2) AS prod_3_plus
FROM   v_customer_band
GROUP  BY age_band
ORDER  BY age_band;

-- Q6. Zero-balance customers: are they more or less likely to leave?
SELECT CASE WHEN balance = 0 THEN 'Zero balance' ELSE 'Has balance' END AS bal_group,
       COUNT(*) AS customers,
       ROUND(100 * AVG(exited), 2) AS churn_rate_pct
FROM   customers
GROUP  BY CASE WHEN balance = 0 THEN 'Zero balance' ELSE 'Has balance' END;

-- ---------- 5. DATA-QUALITY / RECONCILIATION CHECKS --------------------
SELECT COUNT(*) - COUNT(DISTINCT customer_id) AS duplicate_ids FROM customers;
SELECT COUNT(*) AS rows_without_age_band
FROM   customers c WHERE NOT EXISTS
       (SELECT 1 FROM age_band b WHERE c.age BETWEEN b.age_from AND b.age_to);
SELECT COUNT(*) AS unknown_geography FROM customers WHERE geography = 'Unknown';
