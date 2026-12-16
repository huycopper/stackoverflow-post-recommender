# bm25: câu gốc lên hoặc xuống hạng nhiều nhất khi thêm comment

4166 query có comment. Hạng 10000 nghĩa là không có trong top lưu lại.

## Comment giúp

### Query 76784564: hạng 10000 → 1

- Tiêu đề query: Python: 'OptionEngine' object has no attribute 'execute'
- Câu gốc 75309237: read_sql_query() throws "'OptionEngine' object has no attribute 'execute'" with SQLAlchemy 2.0.0
- Comment: The answer here [link] does not use the read_sql_query shortcut.

### Query 77391637: hạng 10000 → 1

- Tiêu đề query: `NotImplementedError()` vs `NotImplementedError` - which is right?
- Câu gốc 19768515: Is there a difference between raising Exception class and Exception instance?
- Comment: The argument to raise is an instance of an exception, not the exception class itself. So you need () to call the constructor function.
Read any tutorial on raising exceptions, they all show the correct way to do it. There's nothing special about abstract methods that suggests anything different.
Read the docs: docs.python.org/3/reference/…
"If [the expression] is a class, the exception instance will be obtained when needed by instantiating the class with no arguments." (cc @Barmar)

### Query 41131768: hạng 10000 → 1

- Tiêu đề query: How can I fix IndentationError: "expected an indented block"?
- Câu gốc 45621722: I'm getting an IndentationError (or a TabError). How do I fix it?
- Comment: One of the many great things about Python is that its' error and failure handling is fantastic. This means that the errors mean what they say and don't mean what they don't say. The following is a great resource for searching when you get errors: docs.python.org/3.5/library/exceptions.html
Was the code copied from the a web page?
How is this not a duplicate? It was 8 years after the launch of Stack Overflow.
Candidate (see also its linked questions): [link]

## Comment làm hại

### Query 10464301: hạng 1 → 10000

- Tiêu đề query: How to use multiple versions of Python without uninstallation
- Câu gốc 2547554: Multiple Python versions on the same machine?
- Comment: Just install multiple versions.
Python 2 and 3 can be installed side-by-side. Why do you need to uninstall and reinstall?
WIndows. Yes it can be installed side-by-side. But, may be its a dumb question - how do i invoke the appropriate version (shell) from a python code ? When I say run module, it always runs on 3.0 which throws an error for nltk.
just set back the path. You can use different python on window easily
Not a unique situation. I'm using a package (pdfminer) that requires 2.x

### Query 69078132: hạng 1 → 10000

- Tiêu đề query: Retreive column names from the table in sqlalchemy
- Câu gốc 24959589: get table columns from sqlAlchemy table model
- Comment: column_names = [c.name for c in student.__table__.columns]
.__table__ is not showing up as option instead tablename comes what other way?
If you mean "not showing up" when you invoke code completion in your IDE then that doesn't necessarily mean that the attribute does not exist. (It doesn't show up in PyCharm for me, either, but it does exist.)
Please clarify your specific problem or provide additional details to highlight exactly what you need. As it's currently written, it's hard to tell exactly what you

### Query 76697154: hạng 2 → 10000

- Tiêu đề query: using Break with list / dictionary comprehension in Python
- Câu gốc 9572833: Using break in a list comprehension
- Comment: Please clarify your specific problem or provide additional details to highlight exactly what you need. As it's currently written, it's hard to tell exactly what you're asking.
It looks like you don't want a list comprehension. Perhaps a generator expression where you only take the first result.
