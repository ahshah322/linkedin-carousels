"""Build .NET carousel PDFs from template/ using per-topic specs.
Usage: python3 tools/build_dotnet.py [slug ...]   (no args = all)
Writes dotnet/<slug>.pdf (work files go to build-dotnet/<slug>/, git-ignored).
"""
import html, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = lambda n: open(f"{ROOT}/template/{n}.dc.html").read()
E = html.escape

KW = {"true", "false", "null", "if", "try", "finally", "this", "protected", "lock",
      "public", "private", "class", "interface", "abstract", "override", "static", "readonly", "const", "void",
      "int", "string", "decimal", "double", "var", "new", "async", "await", "get", "set", "return", "bool", "using", "sealed", "virtual", "foreach", "in"}
PURPLE, NAME, STR, COM = "#A894FF", "#E4DEFF", "#FFC8A6", "#B9B5D2"


def hl(line):
    if not line.strip():
        return '<div style="white-space:pre">&nbsp;</div>\n'
    out, prev = [], None
    for tok in re.findall(r'//.*|"[^"]*"|\w+|\s+|.', line):
        if tok.startswith("//"):
            out.append(f'<span style="color:{COM}">{E(tok)}</span>')
        elif tok.startswith('"'):
            out.append(f'<span style="color:{STR}">{E(tok)}</span>')
        elif tok in KW:
            out.append(f'<span style="color:{PURPLE}">{E(tok)}</span>')
        elif prev in ("class", "interface") and re.match(r"\w+", tok):
            out.append(f'<span style="color:{NAME}">{E(tok)}</span>')
        else:
            out.append(E(tok))
        if tok.strip():
            prev = tok
    return f'<div style="white-space:pre">{"".join(out)}</div>\n'


def size(text, base, avail, k=0.6):
    return min(base, int(avail / (len(text) * k)))


def code_block(h, code):
    return re.sub(r'(?:<div style="white-space:pre">.*?</div>\n)+',
                  lambda m: "".join(hl(l) for l in code.split("\n")), h, count=1, flags=re.S)


def seq(h, pattern, vals, flags=re.S):
    it = iter(vals)
    return re.sub(pattern, lambda m: m.group(1) + E(next(it)) + m.group(m.lastindex), h, flags=flags)


def concept(h, c):
    h = re.sub(r"font:800 104px/1\.05", f"font:800 {size(c['h1'], 104, 690, 0.56)}px/1.05", h)
    h = re.sub(r"(<h1[^>]*>)[^<]*(</h1>)", lambda m: m.group(1) + E(c["h1"]) + m.group(2), h, count=1)
    h = re.sub(r'(letter-spacing:0\.08em;padding:14px 28px;border-radius:999px;">)[^<]*(</span>)',
               lambda m: m.group(1) + E(c["pill"]) + m.group(2), h, count=1)
    h = re.sub(r'(<p style="margin:10px 0 0 0;[^>]*>)[^<]*(</p>)', lambda m: m.group(1) + E(c["sub"]) + m.group(2), h, count=1)
    h = code_block(h, c["code"])
    h = seq(h, r'(color:#EDE8FF">)(.*?)(</span></div>)', c["how"])
    h = re.sub(r"(USE IT FOR</span>\n<span[^>]*>)[^<]*(</span>)", lambda m: m.group(1) + E(c["use"]) + m.group(2), h)
    h = re.sub(r"(WATCH OUT</span></span>\n<span[^>]*>)[^<]*(</span>)", lambda m: m.group(1) + E(c["watch"]) + m.group(2), h)
    return h


def cover(h, s):
    a, b = s["words"]
    h = seq(h, r"(font:800 172px/1\.0 'Nunito',sans-serif;[^>]*>)(.*?)(</span>)", [a, b])
    sizes = iter([size(a, 172, 900), size(b, 172, 900)])
    h = re.sub(r"font:800 172px/1\.0", lambda m: f"font:800 {next(sizes)}px/1.0", h)
    h = re.sub(r'(<p style="margin:34px 0 0 0;[^>]*>)[^<]*(</p>)', lambda m: m.group(1) + E(s["tag"]) + m.group(2), h, count=1)
    h = seq(h, r"(font:500 32px/1\.2 'Nunito',sans-serif;color:#fff\">)(.*?)(</span>)", s["agenda"])
    return h


def compare(h, s):
    a, b = s["words"]
    pills = iter(s["pills"])
    h = re.sub(r'(letter-spacing:0\.08em;padding:14px 28px;border-radius:999px;">)[^<]*(</span>)',
               lambda m: m.group(1) + E(next(pills)) + m.group(2), h)
    rows = iter(s["rows"])

    def row(m):
        l, x, y = next(rows)
        return m.group(1) + E(l) + m.group(3) + E(x) + m.group(5) + E(y) + m.group(7)

    h = re.sub(r"(padding:18px 0\">)(.*?)(</div><div[^>]*#8B6CFF[^>]*\">)(.*?)(</div><div[^>]*#C9BCFF[^>]*\">)(.*?)(</div>)", row, h, flags=re.S)
    h = re.sub(r"(RULE OF THUMB</span>\n<span[^>]*>)[^<]*(</span>)", lambda m: m.group(1) + E(s["rule"]) + m.group(2), h)
    return h


def cta(h, s):
    a, b = s["words"]
    h = re.sub(r'Class or (<span style="[^"]*">)Struct(</span>\?)',
               lambda m: f'{E(s["cta_a"])} or {m.group(1)}{E(s["cta_b"])}{m.group(2)}', h)
    h = re.sub(r'(<p style="margin:16px 0 0 0;[^>]*>)[^<]*(</p>)', lambda m: m.group(1) + E(s["cta_sub"]) + m.group(2), h, count=1)
    return h


AGENDA = ["{0}", "Real C# code for both", "When to pick which in real projects", "The pitfall to watch for",
          "A side-by-side comparison table"]


def spec(**k):
    return k


SPECS = {}

SPECS["class-vs-interface"] = spec(
    words=("Class", "Interface"), tag="One gives you code. The other a promise.",
    agenda=[x.format("What each one defines") for x in AGENDA], pills=("CLASS", "INTERFACE"),
    a=dict(h1="Class", pill="CLASS", sub="Blueprint · state and implementation",
           code='public class EmailSender\n{\n    public string Host { get; set; } = "smtp";\n    public void Send(string to) { }\n}\n\nvar sender = new EmailSender();\nsender.Send("ali@dev.com");',
           how=["Holds state and real implementation", "Created with new", "Inherits from only one base class"],
           use="Concrete types that do the work, like services and entities.",
           watch="Depending on one directly makes it hard to swap or mock."),
    b=dict(h1="Interface", pill="INTERFACE", sub="Contract · what a type must offer",
           code='public interface IEmailSender\n{\n    void Send(string to);\n}\n\npublic class SmtpSender : IEmailSender\n{\n    public void Send(string to) { }\n}',
           how=["Lists members, holds no instance state", "Cannot be created with new", "A type can implement many"],
           use="Loose coupling, dependency injection and easy mocking.",
           watch="Do not add one per class by default. Wait for a real need."),
    rows=[("Purpose", "Defines how it works", "Defines what it offers"), ("State", "Fields and state", "No instance fields"),
          ("Create", "Yes, with new", "No, not directly"), ("Inherit", "One base class", "Many interfaces"),
          ("Members", "Fully implemented", "Signatures (defaults C# 8+)"), ("Testing", "Harder to mock", "Easy to mock"),
          ("Best for", "Concrete behavior", "Contracts and DI")],
    rule="Build with classes. Depend on interfaces so you can swap and test.",
    cta_a="Class", cta_b="Interface", cta_sub="Do you design around interfaces first? Tell me in the comments.")

SPECS["abstract-class-vs-interface"] = spec(
    words=("Abstract Class", "Interface"), tag="Shared code or shared capability?",
    agenda=[x.format("What each one is for") for x in AGENDA], pills=("ABSTRACT", "INTERFACE"),
    a=dict(h1="Abstract Class", pill="ABSTRACT", sub="Shared base · code for related types",
           code='public abstract class Shape\n{\n    public string Name { get; set; } = "";\n    public abstract double Area();\n    public void Log() => Console.WriteLine(Name);\n}\n\nvar s = new Shape();  // compile error',
           how=["Holds fields, constructors and logic", "Mixes abstract and ready members", "A type can inherit only one"],
           use="Closely related types that share state or common logic.",
           watch="Cannot be created with new, and it uses up your one base class."),
    b=dict(h1="Interface", pill="INTERFACE", sub="Shared capability · works across any types",
           code='public interface IPrintable\n{\n    void Print();\n}\n\npublic class Invoice : IPrintable\n{\n    public void Print() { }\n}',
           how=["Describes what a type can do", "No fields or constructors", "Many per type, even unrelated"],
           use="A capability unrelated types share, like IDisposable or IComparable.",
           watch="No shared state to reuse across implementers."),
    rows=[("Fields", "Yes", "No instance fields"), ("Constructor", "Yes", "No"),
          ("Code", "Implemented and abstract", "Signatures (defaults C# 8+)"), ("Inherit", "Only one", "Many"),
          ("Relation", "Related types", "Any types"), ("Create", "No, not directly", "No, not directly"),
          ("Best for", "Shared base logic", "Shared capability")],
    rule="Related types sharing logic? Abstract class. Same ability across unrelated types? Interface.",
    cta_a="Abstract Class", cta_b="Interface", cta_sub="Which one do you reach for first? Tell me in the comments.")

SPECS["field-vs-property"] = spec(
    words=("Field", "Property"), tag="Looks the same. Protects very differently.",
    agenda=[x.format("How each one stores data") for x in AGENDA], pills=("FIELD", "PROPERTY"),
    a=dict(h1="Field", pill="FIELD", sub="Raw storage · direct access",
           code='public class Account\n{\n    public decimal Balance;  // field\n}\n\nvar a = new Account();\na.Balance = -500;  // no validation',
           how=["A variable declared in a class", "Direct access, no logic", "Cannot live in an interface"],
           use="Private backing storage, like private readonly fields.",
           watch="A public field lets anyone set any value. System.Text.Json skips it by default."),
    b=dict(h1="Property", pill="PROPERTY", sub="Controlled access · get and set",
           code='public class Account\n{\n    private decimal _balance;\n    public decimal Balance\n    {\n        get => _balance;\n        set => _balance = Math.Max(0, value);\n    }\n}',
           how=["Get and set accessors wrap the data", "Can validate, compute or be read-only", "Works in interfaces and data binding"],
           use="Anything public: models, DTOs, settings. { get; set; } is the default.",
           watch="A property can hide slow logic. Keep getters cheap."),
    rows=[("Stores", "Data directly", "Via get and set"), ("Validate", "Not possible", "Built into set"),
          ("Read-only", "readonly keyword", "Omit set, or use init"), ("Interface", "Not allowed", "Allowed"),
          ("Binding", "Not supported", "Supported"), ("Serialize", "Skipped by default", "Supported"),
          ("Best for", "Private backing data", "Public API")],
    rule="Keep fields private. Expose data through properties.",
    cta_a="Field", cta_b="Property", cta_sub="Do you ever use a public field on purpose? Tell me in the comments.")

SPECS["property-vs-method"] = spec(
    words=("Property", "Method"), tag="Same dot. Different promise.",
    agenda=[x.format("What each one promises") for x in AGENDA], pills=("PROPERTY", "METHOD"),
    a=dict(h1="Property", pill="PROPERTY", sub="Looks like data · no parentheses",
           code='public class Order\n{\n    public decimal Subtotal { get; set; }\n    public decimal Tax { get; set; }\n    public decimal Total => Subtotal + Tax;\n}\n\nConsole.WriteLine(order.Total);',
           how=["Read like a field, no parentheses", "No parameters (indexers aside)", "Cheap and free of side effects"],
           use="Simple values and cheap calculations, like order.Total.",
           watch="A slow or throwing getter surprises every caller."),
    b=dict(h1="Method", pill="METHOD", sub="Does work · parentheses and parameters",
           code='public class Order\n{\n    public decimal Subtotal { get; set; }\n    public decimal Tax { get; set; }\n    public decimal CalculateTotal(decimal off)\n    {\n        return Subtotal + Tax - off;\n    }\n}',
           how=["Takes parameters", "Can do heavy work or change state", "Can throw or run async"],
           use="Actions and work with side effects: Save, Send, Calculate.",
           watch="If it reads like a verb, make it a method."),
    rows=[("Syntax", "No parentheses", "Parentheses"), ("Input", "None", "Any parameters"),
          ("Cost", "Cheap to read", "Can be heavy"), ("Effects", "Avoid them", "Allowed"),
          ("Async", "Not practical", "Yes, with Task"), ("Naming", "A noun", "A verb"),
          ("Best for", "Data-like values", "Actions and work")],
    rule="Noun for data, verb for work. If it could surprise the caller, make it a method.",
    cta_a="Property", cta_b="Method", cta_sub="What is your rule for choosing? Tell me in the comments.")

SPECS["const-vs-readonly"] = spec(
    words=("const", "readonly"), tag="Both stay fixed. When is the question.",
    agenda=[x.format("When each value is fixed") for x in AGENDA], pills=("CONST", "READONLY"),
    a=dict(h1="const", pill="CONST", sub="Compile-time · baked into callers",
           code='public class Limits\n{\n    public const int MaxRetries = 3;\n    public const string Name = "Api";\n}\n\nvar n = Limits.MaxRetries;  // inlined',
           how=["Value fixed at compile time", "Primitives, strings, enums, null", "Implicitly static"],
           use="True constants that never change, like Pi or days in a week.",
           watch="A public const is baked into callers. Change it and they must recompile."),
    b=dict(h1="readonly", pill="READONLY", sub="Runtime · set once, then fixed",
           code='public class Client\n{\n    public readonly string Id;\n    public readonly List<int> Tags = new();\n    public Client(string id) => Id = id;\n}\n\n// Tags.Add(1) still works',
           how=["Set at declaration or in the constructor", "Works with any type", "Can differ per instance"],
           use="Values known at startup or created per instance.",
           watch="It blocks reassigning, not mutating. Tags.Add still works."),
    rows=[("Set when", "Compile time", "Runtime"), ("Types", "Primitives, string, enum", "Any type"),
          ("Static", "Always", "Optional"), ("Instance", "Same for all", "Can differ"),
          ("Compiled", "Inlined into callers", "Normal field read"), ("Library", "Callers recompile", "Callers unaffected"),
          ("Best for", "True constants", "Startup values")],
    rule="const for values that never change. readonly for everything else.",
    cta_a="const", cta_b="readonly", cta_sub="Ever been bitten by a const that should be readonly? Tell me.")

SPECS["static-class-vs-singleton"] = spec(
    words=("Static Class", "Singleton"), tag="One copy either way. Only one can be injected.",
    agenda=[x.format("What each one really is") for x in AGENDA], pills=("STATIC", "SINGLETON"),
    a=dict(h1="Static Class", pill="STATIC", sub="No instance · members live on the type",
           code='public static class TaxCalc\n{\n    public static decimal Rate = 0.17m;\n    public static decimal Apply(decimal x)\n        => x * (1 + Rate);\n}\n\nvar total = TaxCalc.Apply(100m);',
           how=["No instance, members live on the type", "Cannot implement an interface", "Static ctor runs once, on first use"],
           use="Pure helpers and extension methods that hold no state.",
           watch="Static mutable state is shared by every thread and every test."),
    b=dict(h1="Singleton", pill="SINGLETON", sub="One object · created once, then shared",
           code='public interface IClock\n{\n    DateTime Now { get; }\n}\n\npublic sealed class SystemClock : IClock\n{\n    public DateTime Now => DateTime.UtcNow;\n}\n\nservices.AddSingleton<IClock, SystemClock>();',
           how=["A real object with one shared instance", "Implements interfaces, can be injected", "Lifetime owned by the DI container"],
           use="Shared services like caches, clocks and config readers.",
           watch="It must be thread-safe, and never capture a scoped service."),
    rows=[("Instance", "None", "One object"), ("Interface", "Not allowed", "Allowed"),
          ("Inject", "Not possible", "Yes, via DI"), ("Testing", "Hard to mock", "Easy to fake"),
          ("Init", "On first access", "Lazy<T> or DI"), ("State", "Global, shared", "Owned by object"),
          ("Best for", "Pure helpers", "Shared services")],
    rule="Stateless helper? Static class. State or dependencies? A singleton registered in DI.",
    cta_a="Static Class", cta_b="Singleton", cta_sub="Where do you draw the line? Tell me in the comments.")

SPECS["inheritance-vs-composition"] = spec(
    words=("Inheritance", "Composition"), tag="Is-a or has-a? Senior code leans one way.",
    agenda=[x.format("How each one reuses code") for x in AGENDA], pills=("IS-A", "HAS-A"),
    a=dict(h1="Inheritance", pill="IS-A", sub="Reuse by extending a base class",
           code='public class Notifier\n{\n    public virtual void Send(string m) { }\n}\n\npublic class SmsNotifier : Notifier\n{\n    public override void Send(string m) { }\n}\n// Sms + Email + Slack = class explosion',
           how=["Child reuses and overrides base logic", "Relationship fixed at compile time", "Only one base class in C#"],
           use="True is-a hierarchies with a stable base behaviour.",
           watch="Base changes ripple into every child: the fragile base class."),
    b=dict(h1="Composition", pill="HAS-A", sub="Reuse by holding other objects",
           code='public class AlertService\n{\n    private readonly IChannel[] _channels;\n    public AlertService(IChannel[] channels)\n        => _channels = channels;\n    public void Send(string m)\n    {\n        foreach (var c in _channels) c.Send(m);\n    }\n}',
           how=["Holds parts behind interfaces", "Behaviour swapped at runtime via DI", "Mix many behaviours, no deep trees"],
           use="Services, strategies and decorators that change over time.",
           watch="Too many tiny parts hides the flow. Compose with purpose."),
    rows=[("Relation", "Is-a", "Has-a"), ("Coupling", "Tight to the base", "Loose, via interfaces"),
          ("Change", "Compile time", "Runtime, via DI"), ("Reuse", "One base class", "Many components"),
          ("Testing", "Base comes along", "Mock each part"), ("Risk", "Fragile base class", "More wiring"),
          ("Best for", "Stable hierarchies", "Changing behaviour")],
    rule="Favour composition. Inherit only for a true is-a with a stable base.",
    cta_a="Inheritance", cta_b="Composition", cta_sub="Which one does your codebase lean on? Tell me in the comments.")


SPECS["dispose-vs-finalize"] = spec(
    section="OOP & Advanced C#",
    words=("Dispose", "Finalize"), tag="Both clean up. Only one runs when you say.",
    agenda=[x.format("Who calls each one, and when") for x in AGENDA], pills=("DISPOSE", "FINALIZE"),
    a=dict(h1="Dispose", pill="DISPOSE", sub="Deterministic · you decide when",
           code='public sealed class Report : IDisposable\n{\n    private readonly FileStream _fs =\n        File.OpenWrite("r.txt");\n    public void Dispose() => _fs.Dispose();\n}\n\nusing var r = new Report();\n// Dispose runs at the end of scope',
           how=["Called by your code or a using block", "Runs right away, on your thread", "Frees files, sockets, DB connections"],
           use="Anything holding a file, stream, connection or other handle.",
           watch="Forget using and the resource stays open far longer than you think."),
    b=dict(h1="Finalize", pill="FINALIZE", sub="Non-deterministic · the GC decides when",
           code='public class NativeBuffer\n{\n    private IntPtr _ptr =\n        Marshal.AllocHGlobal(1024);\n\n    ~NativeBuffer()  // finalizer\n    {\n        Marshal.FreeHGlobal(_ptr);\n    }\n}',
           how=["Written as ~ClassName(), never called", "Runs later on the GC finalizer thread", "Object survives one extra GC cycle"],
           use="A last-chance safety net for raw unmanaged memory or handles.",
           watch="Prefer SafeHandle. If you add one, call GC.SuppressFinalize in Dispose."),
    rows=[("Called by", "Your code or using", "The garbage collector"), ("Timing", "Deterministic", "Non-deterministic"),
          ("Thread", "Caller's thread", "Finalizer thread"), ("Syntax", "IDisposable.Dispose()", "~ClassName()"),
          ("Cost", "Cheap", "Extra GC cycle"), ("Cleans", "Managed and unmanaged", "Unmanaged only"),
          ("Best for", "Everyday cleanup", "Safety net")],
    rule="Implement IDisposable and wrap it in using. Add a finalizer only for raw unmanaged handles.",
    cta_a="Dispose", cta_b="Finalize", cta_sub="When did you last write a finalizer? Tell me in the comments.")

SPECS["ienumerable-vs-iqueryable"] = spec(
    section="OOP & Advanced C#",
    words=("IEnumerable", "IQueryable"), tag="Same LINQ. Very different SQL.",
    agenda=[x.format("Where each query actually runs") for x in AGENDA], pills=("IENUMERABLE", "IQUERYABLE"),
    a=dict(h1="IEnumerable", pill="IENUMERABLE", sub="In memory · LINQ to Objects",
           code='IEnumerable<Order> orders = db.Orders;\n\nvar big = orders\n    .Where(o => o.Total > 1000)\n    .ToList();\n// SELECT * FROM Orders\n// filter runs in C#, in memory',
           how=["Works on data already in memory", "Takes Func<T, bool> delegates", "Filters run in C# after loading"],
           use="Lists, arrays and results you have already loaded.",
           watch="On a DbSet it pulls the whole table before filtering."),
    b=dict(h1="IQueryable", pill="IQUERYABLE", sub="At the source · translated to SQL",
           code='IQueryable<Order> orders = db.Orders;\n\nvar big = orders\n    .Where(o => o.Total > 1000)\n    .ToList();\n// SELECT ... FROM Orders\n// WHERE Total > 1000',
           how=["Builds an expression tree", "The provider translates it to SQL", "Only matching rows come back"],
           use="EF Core queries with filters, sorting and paging.",
           watch="Methods EF Core cannot translate throw at runtime."),
    rows=[("Runs", "In memory, in C#", "At the data source"), ("Takes", "Func delegates", "Expression trees"),
          ("Filtering", "After loading", "Inside the SQL query"), ("Data moved", "Every row", "Only matches"),
          ("Inherits", "Base interface", "Extends IEnumerable"), ("Execution", "Deferred", "Deferred"),
          ("Best for", "In-memory data", "Database queries")],
    rule="Keep it IQueryable while you build the query. Call ToList() last.",
    cta_a="IEnumerable", cta_b="IQueryable", cta_sub="Ever loaded a whole table by accident? Tell me in the comments.")

SPECS["thread-vs-task"] = spec(
    section="OOP & Advanced C#",
    words=("Thread", "Task"), tag="One you manage. The other the pool manages.",
    agenda=[x.format("What each one costs to run") for x in AGENDA], pills=("THREAD", "TASK"),
    a=dict(h1="Thread", pill="THREAD", sub="OS thread · you manage it",
           code='var t = new Thread(() =>\n{\n    Console.WriteLine("Working...");\n});\nt.Start();\nt.Join();  // block until it ends\n// no result, no await',
           how=["A dedicated OS thread with its own stack", "About 1 MB of stack reserved each", "No result value or built-in cancel"],
           use="Long-running dedicated work, or custom priority and apartment state.",
           watch="One thread per request burns memory and context switches."),
    b=dict(h1="Task", pill="TASK", sub="Unit of work · the pool runs it",
           code='Task<int> t = Task.Run(() =>\n{\n    return 6 * 7;\n});\n\nint result = await t;  // 42\n// pooled thread, awaitable',
           how=["Runs on the shared thread pool", "Carries a result or an exception", "Supports await, cancel and chaining"],
           use="Almost all background and async work in modern .NET.",
           watch="Task.Run around I/O wastes a thread. Await the async API."),
    rows=[("Level", "Low-level OS thread", "High-level abstraction"), ("Runs on", "Its own thread", "Thread pool"),
          ("Result", "None built-in", "Task<T>"), ("Errors", "Crash if unhandled", "Rethrown on await"),
          ("Cancel", "Manual flags", "CancellationToken"), ("Cost", "Heavy to create", "Cheap, pooled"),
          ("Best for", "Dedicated long work", "Everyday async work")],
    rule="Reach for Task by default. Create a Thread only when you need full control.",
    cta_a="Thread", cta_b="Task", cta_sub="When did you last write new Thread()? Tell me in the comments.")

SPECS["task-vs-async-await"] = spec(
    section="OOP & Advanced C#",
    words=("Task", "async/await"), tag="One is the work. The other is how you wait.",
    agenda=[x.format("What each one actually does") for x in AGENDA], pills=("TASK", "ASYNC/AWAIT"),
    a=dict(h1="Task", pill="TASK", sub="The promise · work that finishes later",
           code='Task<string> t =\n    http.GetStringAsync(url);\n\n// do other work here...\n\nstring html = t.Result;  // blocks!',
           how=["Represents work that finishes later", "Holds the result or the exception", "Combine many with Task.WhenAll"],
           use="Starting work and running calls together with Task.WhenAll.",
           watch=".Result and .Wait() block the thread and can deadlock."),
    b=dict(h1="async/await", pill="ASYNC/AWAIT", sub="The syntax · wait without blocking",
           code='public async Task<int> GetLenAsync(\n    string url)\n{\n    string html =\n        await http.GetStringAsync(url);\n    return html.Length;\n}',
           how=["The compiler builds a state machine", "await frees the thread while waiting", "Exceptions flow like normal code"],
           use="Any I/O: HTTP calls, database queries, file access.",
           watch="Avoid async void outside event handlers."),
    rows=[("What", "A type: Task<T>", "Language keywords"), ("Role", "Represents the work", "Waits for the work"),
          ("Blocking", ".Result blocks", "await does not block"), ("Errors", "AggregateException", "Original exception"),
          ("Combine", "WhenAll, WhenAny", "await Task.WhenAll"), ("Needs", "Nothing extra", "An async method"),
          ("Best for", "Running work together", "Readable async code")],
    rule="Return a Task and await it. Never block on .Result or .Wait().",
    cta_a="Task", cta_b="async/await", cta_sub="Have you hit a .Result deadlock? Tell me in the comments.")


def build(slug):
    s = SPECS[slug]
    d = f"{ROOT}/build-dotnet/{slug}"
    os.makedirs(d, exist_ok=True)
    pages = {"1-cover": cover(T("1-cover"), s), "2-concept-a": concept(T("2-concept-a"), s["a"]),
             "3-concept-b": concept(T("3-concept-b"), s["b"]), "4-compare": compare(T("4-compare"), s),
             "5-cta": cta(T("5-cta"), s)}
    for n, h in pages.items():
        if s.get("section"):
            h = h.replace("C# FUNDAMENTALS", E(s["section"].upper()))
        open(f"{d}/{n}.dc.html", "w").write(h)
    out = f"{d}/{slug}.pdf"
    subprocess.run([sys.executable, f"{ROOT}/tools/render.py", d, out], check=True)
    os.makedirs(f"{ROOT}/dotnet", exist_ok=True)
    os.replace(out, f"{ROOT}/dotnet/{slug}.pdf")


if __name__ == "__main__":
    for slug in (sys.argv[1:] or SPECS):
        build(slug)
