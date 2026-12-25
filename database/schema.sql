CREATE DATABASE IF NOT EXISTS krikbuzz_live CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE krikbuzz_live;
CREATE TABLE IF NOT EXISTS users (
 id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(100) NOT NULL,
 email VARCHAR(150) UNIQUE NOT NULL, password VARCHAR(255) NOT NULL,
 role ENUM('fan','admin') NOT NULL DEFAULT 'fan', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS matches (
 id VARCHAR(50) PRIMARY KEY, team1 VARCHAR(100), team2 VARCHAR(100),
 runs INT DEFAULT 0, wickets INT DEFAULT 0, legal_balls INT DEFAULT 0, status VARCHAR(30) DEFAULT 'live'
);
CREATE TABLE IF NOT EXISTS balls (
 id INT AUTO_INCREMENT PRIMARY KEY, match_id VARCHAR(50) NOT NULL, seq INT NOT NULL,
 innings INT NOT NULL, over_number INT NOT NULL, ball_number INT NOT NULL,
 batsman VARCHAR(100), bowler VARCHAR(100), runs INT DEFAULT 0, extras INT DEFAULT 0,
 is_wicket BOOLEAN DEFAULT FALSE, is_legal BOOLEAN DEFAULT TRUE, commentary TEXT,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, UNIQUE KEY uq_ball_match_seq(match_id,seq),
 FOREIGN KEY(match_id) REFERENCES matches(id)
);
CREATE TABLE IF NOT EXISTS predictions (
 id INT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, match_id VARCHAR(50) NOT NULL,
 innings INT NOT NULL, over_number INT NOT NULL, bucket VARCHAR(10) NOT NULL, points INT DEFAULT 0,
 UNIQUE KEY uq_prediction_user_match_over(user_id,match_id,innings,over_number),
 FOREIGN KEY(user_id) REFERENCES users(id), FOREIGN KEY(match_id) REFERENCES matches(id)
);
CREATE TABLE IF NOT EXISTS chats (
 id INT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, match_id VARCHAR(50) NOT NULL,
 message TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(user_id) REFERENCES users(id), FOREIGN KEY(match_id) REFERENCES matches(id)
);
INSERT IGNORE INTO matches(id,team1,team2,runs,wickets,legal_balls,status)
VALUES('demo','India','Australia',0,0,0,'live');
-- Promote your own account to admin after signing up. Replace the email:
-- UPDATE users SET role='admin' WHERE email='your-email@example.com';
