-- app_sqlite.sql (linux-apps-0260): deterministic SQLite 3.47.2 test for Incudela's Linux compat sandbox.
CREATE TABLE pkgs(id INTEGER PRIMARY KEY, name TEXT, score INTEGER);
INSERT INTO pkgs(name, score) VALUES ('lua', 54), ('sqlite', 347), ('bash', 52), ('grep', 311);
CREATE TABLE tags(pkg_id INTEGER, tag TEXT);
INSERT INTO tags VALUES (1,'lang'),(2,'db'),(3,'shell'),(4,'text');
SELECT 'sqlite-app: rows=' || count(*) || ' sum=' || sum(score) || ' top=' ||
  (SELECT p.name || ':' || t.tag FROM pkgs p JOIN tags t ON p.id=t.pkg_id ORDER BY p.score DESC LIMIT 1)
FROM pkgs;
