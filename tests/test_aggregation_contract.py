"""Row-level fixture checks aggregation contracts, not LLM SQL execution accuracy."""
import sqlite3
from app.data import generate_catalog

def test_count_sum_and_dedup_are_not_interchangeable():
    db=sqlite3.connect(':memory:')
    db.executescript('''
      CREATE TABLE ledger(global_tx_id TEXT, day TEXT);
      INSERT INTO ledger VALUES ('SYNTH_TX_A','SYNTH_DAY_1'),('SYNTH_TX_B','SYNTH_DAY_1'),('SYNTH_TX_C','SYNTH_DAY_2');
      CREATE TABLE daily AS SELECT day, count(*) AS txn_count FROM ledger GROUP BY day;
      CREATE TABLE request AS SELECT * FROM ledger UNION ALL SELECT * FROM ledger;
    ''')
    scalar=lambda sql:db.execute(sql).fetchone()[0]
    assert scalar('SELECT count(*) FROM ledger')==3
    assert scalar('SELECT count(*) FROM daily')==2
    assert scalar('SELECT sum(txn_count) FROM daily')==3
    assert scalar('SELECT count(*) FROM request')==6
    assert scalar('SELECT count(DISTINCT global_tx_id) FROM request')==3
    tables={t.table_id:t for t in generate_catalog()}
    assert tables['다온_1_daily'].aggregation_rules['count']=='SUM(txn_count)'
    assert tables['다온_1_ledger'].deduplication_key==['global_tx_id']
    db.close()
