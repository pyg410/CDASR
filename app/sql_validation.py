"""SQLite read-only validation and execution over explicitly allowed schema.

Validation prepares EXPLAIN; execution uses the exact validated SQL under the
same authorizer. No model output is trusted as executable SQL by default.
"""
from dataclasses import dataclass
import sqlite3
import sqlglot
from sqlglot import exp

FUNCTIONS={'count','sum','avg','min','max','round','coalesce','nullif','abs','strftime','date','cast','lower','upper'}

@dataclass(frozen=True)
class ValidatedSQL:
    text: str
    allowed: tuple


def authorizer(allowed):
    def check(action,arg1,arg2,database,trigger):
        if action==sqlite3.SQLITE_SELECT:return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_READ:
            return sqlite3.SQLITE_OK if (database=='main' or database is None and arg2=='') and arg1 in allowed and (arg2 in allowed[arg1] or arg2=='') else sqlite3.SQLITE_DENY
        if action==sqlite3.SQLITE_FUNCTION:
            return sqlite3.SQLITE_OK if (arg2 or arg1 or '').lower() in FUNCTIONS else sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_DENY
    return check


def validate_sql(db,sql,allowed):
    if len(sql)>20000:raise ValueError('SQL too long')
    try:
        statements=sqlglot.parse(sql,read='sqlite')
        if len(statements)!=1 or not isinstance(statements[0],exp.Query):raise ValueError('Only one SELECT query is allowed')
        if any(t.db not in ['', 'main'] or t.catalog for t in statements[0].find_all(exp.Table)):raise ValueError('External schema is forbidden')
    except sqlglot.errors.ParseError as exc:raise ValueError('Invalid SQL') from exc
    db.set_authorizer(authorizer(allowed))
    try:
        # sqlite3 permits exactly one statement; the authorizer denies DDL/DML,
        # PRAGMA, ATTACH, unknown functions, hidden tables and hidden columns.
        db.execute('EXPLAIN '+sql).fetchall()
    except sqlite3.Error as exc:raise ValueError('SQL rejected: '+str(exc)) from exc
    finally:db.set_authorizer(None)
    return ValidatedSQL(sql,tuple((t,tuple(sorted(cols))) for t,cols in sorted(allowed.items())))


def execute_sql(db,validated,max_steps=100000):
    allowed={t:set(cols) for t,cols in validated.allowed}
    checked=validate_sql(db,validated.text,allowed)
    db.set_authorizer(authorizer(allowed));steps=0
    def progress():
        nonlocal steps
        steps+=100
        return int(steps>max_steps)
    db.set_progress_handler(progress,100)
    try:return db.execute(checked.text).fetchall()
    finally:db.set_authorizer(None);db.set_progress_handler(None,0)
