import pytest
from benchmark.sql_contracts import fixture,run
from app.sql_validation import validate_sql,execute_sql

def test_semantic_rows(tmp_path):assert len(run(tmp_path))==10

@pytest.mark.parametrize('sql',['DELETE FROM ledger','DROP TABLE ledger',"ATTACH DATABASE '/tmp/secret' AS secret",'SELECT load_extension("bad")','SELECT * FROM sqlite_master','SELECT amount FROM ledger; SELECT 1','PRAGMA table_info(ledger)','UPDATE ledger SET amount=0 RETURNING *'])
def test_sql_sandbox(sql):
    db,allowed=fixture()
    with pytest.raises(ValueError):validate_sql(db,sql,allowed)
    assert db.execute('SELECT count(*) FROM ledger').fetchone()[0]==3
    db.close()

def test_column_acl():
    db,_=fixture()
    with pytest.raises(ValueError):validate_sql(db,'SELECT amount FROM ledger',{'ledger':{'tx_id'}})
    valid=validate_sql(db,'SELECT count(DISTINCT tx_id) FROM ledger',{'ledger':{'tx_id'}})
    assert execute_sql(db,valid)==[(3,)]
    db.close()
