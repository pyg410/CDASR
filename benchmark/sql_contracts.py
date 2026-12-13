"""Independent synthetic-row contract checks. Never labelled LLM accuracy."""
import sqlite3
import csv
from pathlib import Path
from app.sql_validation import validate_sql,execute_sql


def fixture():
    db=sqlite3.connect(':memory:',cached_statements=0)
    db.executescript('''
    CREATE TABLE customer(id TEXT PRIMARY KEY, age_group TEXT);
    INSERT INTO customer VALUES ('c1','20s'),('c2','40s');
    CREATE TABLE bank(id TEXT PRIMARY KEY,name TEXT);
    INSERT INTO bank VALUES ('b1','SYNTH_BANK');
    CREATE TABLE account(id TEXT PRIMARY KEY,customer_id TEXT,bank_id TEXT);
    INSERT INTO account VALUES ('a1','c1','b1'),('a2','c2','b1');
    CREATE TABLE ledger(tx_id TEXT PRIMARY KEY,day TEXT,amount REAL,status TEXT,account_id TEXT,domain TEXT);
    INSERT INTO ledger VALUES ('t1','2026-01-01',10,'success','a1','OB'),('t2','2026-01-01',20,'failed','a2','OB'),('t3','2026-01-02',30,'success','a2','EF');
    CREATE TABLE request AS SELECT * FROM ledger UNION ALL SELECT * FROM ledger;
    CREATE TABLE overlap AS SELECT * FROM ledger UNION ALL SELECT * FROM ledger WHERE tx_id='t1';
    CREATE TABLE daily AS SELECT day,count(*) txn_count,sum(amount) amount FROM ledger GROUP BY day;
    CREATE TABLE monthly AS SELECT substr(day,1,7) month,count(*) txn_count,sum(amount) amount FROM ledger GROUP BY month;
    CREATE TABLE tags(tx_id TEXT,tag TEXT);
    INSERT INTO tags VALUES ('t1','x'),('t1','y'),('t2','x');
    ''')
    names=[r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    allowed={t:{r[1] for r in db.execute('PRAGMA table_info('+t+')')} for t in names}
    return db,allowed


def run(out='reports/v3'):
    db,allowed=fixture()
    cases=[('ledger_count','SELECT COUNT(DISTINCT tx_id) FROM ledger',3),
           ('request_duplicate','SELECT COUNT(*) FROM request',6),
           ('request_dedup','SELECT COUNT(DISTINCT tx_id) FROM request',3),
           ('daily_sum','SELECT SUM(txn_count) FROM daily',3),
           ('daily_rows','SELECT COUNT(*) FROM daily',2),
           ('monthly_sum','SELECT SUM(txn_count) FROM monthly',3),
           ('overlap_dedup','SELECT COUNT(DISTINCT tx_id) FROM overlap',3),
           ('failed_count',"SELECT COUNT(*) FROM ledger WHERE status='failed'",1),
           ('multi_hop',"SELECT SUM(l.amount) FROM ledger l JOIN account a ON l.account_id=a.id JOIN customer c ON a.customer_id=c.id WHERE c.age_group='40s'",50),
           ('many_to_many_inflation','SELECT SUM(l.amount) FROM ledger l JOIN tags t ON l.tx_id=t.tx_id',40)]
    rows=[]
    for name,query,expected in cases:
        actual=execute_sql(db,validate_sql(db,query,allowed))[0][0]
        rows.append({'case':name,'expected':expected,'actual':actual,'passed':actual==expected,'evaluation_kind':'semantic_contract_only'})
    db.close();p=Path(out);p.mkdir(parents=True,exist_ok=True)
    with (p/'semantic_contract_results.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
    assert all(r['passed'] for r in rows)
    return rows
if __name__=='__main__':run()
