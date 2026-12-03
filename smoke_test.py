from openai import OpenAI
r = OpenAI().chat.completions.create(
    model="gpt-4o-mini", temperature=0.8,
    messages=[{"role": "user", "content":
        "Schema: CREATE TABLE customers(id INT, name TEXT, city TEXT);\n"
        "Viết một câu SELECT: liệt kê khách ở Hà Nội. Trả lời trong khối ```sql."}])
print(r.choices[0].message.content)