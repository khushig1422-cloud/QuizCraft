"""Built-in sample questions for SkillForge.

These questions are deliberately labelled ``sample`` in the database. They keep
SkillForge fully usable before an AI provider is configured. Each item is a
tuple of::

    (topic, prompt, [option A, option B, option C, option D], correct, explanation)
"""

SAMPLE_QUESTIONS = {
    "physics/class-10": [
        ("Force", "What is the SI unit of force?", ["Joule", "Newton", "Watt", "Pascal"], "B",
         "Force is measured in newtons (N), named after Sir Isaac Newton."),
        ("Motion", "Which formula gives average speed?", ["Distance × time", "Distance ÷ time", "Time ÷ distance", "Force × distance"], "B",
         "Average speed is the total distance travelled divided by the total time taken."),
    ],
    "physics/class-11": [
        ("Force", "What is the approximate acceleration due to gravity on Earth?", ["3.2 m/s²", "9.8 m/s²", "18.6 m/s²", "27.4 m/s²"], "B",
         "Near Earth's surface, gravitational acceleration is approximately 9.8 m/s²."),
        ("Motion", "Which quantity is a vector?", ["Mass", "Temperature", "Velocity", "Energy"], "C",
         "Velocity has both magnitude and direction, so it is a vector quantity."),
    ],
    "physics/class-12": [
        ("Electricity", "What is the SI unit of electric charge?", ["Ampere", "Volt", "Coulomb", "Ohm"], "C",
         "Electric charge is measured in coulombs (C)."),
        ("Light", "The energy of a photon is given by which expression?", ["E = mc²", "E = hf", "E = ½mv²", "E = IR"], "B",
         "Photon energy equals Planck's constant multiplied by frequency: E = hf."),
    ],
    "physics/level-up": [
        ("Modern Physics", "The Schrödinger equation is used to describe what?", ["The wavefunction of a quantum system", "The orbit of a planet", "The resistance of a wire", "The speed of light in glass"], "A",
         "The Schrödinger equation governs how the quantum wavefunction evolves."),
        ("Modern Physics", "Heisenberg's uncertainty principle relates position to which quantity?", ["Charge", "Momentum", "Temperature", "Mass"], "B",
         "The principle places a limit on how precisely position and momentum can be known together."),
    ],
    "chemistry/class-10": [
        ("Atoms", "What is the chemical symbol for sodium?", ["So", "Na", "S", "N"], "B",
         "Sodium's symbol is Na, from its Latin name natrium."),
        ("Acids & Bases", "What is the pH of a neutral aqueous solution at 25°C?", ["0", "5", "7", "14"], "C",
         "A neutral solution has equal concentrations of H⁺ and OH⁻ ions, giving pH 7."),
    ],
    "chemistry/class-11": [
        ("Atoms", "The atomic number of an element equals the number of what?", ["Neutrons", "Protons", "Nucleons", "Electron shells"], "B",
         "Atomic number is the number of protons in an atom's nucleus."),
        ("Reactions", "Which equation represents the ideal gas law?", ["PV = nRT", "F = ma", "E = mc²", "V = IR"], "A",
         "The ideal gas law is PV = nRT, relating pressure, volume, moles and temperature."),
    ],
    "chemistry/class-12": [
        ("Organic Chemistry", "Which functional group is present in alcohols?", ["-COOH", "-OH", "-CHO", "-NH₂"], "B",
         "Alcohols contain the hydroxyl group -OH."),
        ("Organic Chemistry", "What is the molecular formula of benzene?", ["C₂H₆", "C₆H₆", "C₆H₁₂", "CH₄"], "B",
         "Benzene has six carbon and six hydrogen atoms: C₆H₆."),
    ],
    "chemistry/level-up": [
        ("Organic Chemistry", "What is the hybridization of carbon in methane?", ["sp", "sp²", "sp³", "sp³d"], "C",
         "Methane's carbon forms four single bonds and is sp³ hybridized."),
        ("Reactions", "In a reaction mechanism, the slowest step is called the what?", ["Equilibrium step", "Rate-determining step", "Catalytic step", "Chain step"], "B",
         "The slowest elementary step limits the overall reaction rate and is the rate-determining step."),
    ],
    "mathematics/class-10": [
        ("Algebra", "Solve for x: 2x + 3 = 11.", ["2", "3", "4", "5"], "C",
         "Subtract 3 to get 2x = 8, then divide by 2 to get x = 4."),
        ("Geometry", "What is the area of a circle with radius r?", ["2πr", "πr²", "πd", "r²"], "B",
         "The area of a circle is π multiplied by the square of its radius."),
    ],
    "mathematics/class-11": [
        ("Calculus", "What is the derivative of x² with respect to x?", ["x", "2x", "x²", "2"], "B",
         "Using the power rule, d/dx(x²) = 2x."),
        ("Geometry", "Which identity is always true?", ["sin²θ + cos²θ = 1", "sinθ + cosθ = 1", "tanθ = cosθ/sinθ", "sin²θ − cos²θ = 1"], "A",
         "The Pythagorean identity states sin²θ + cos²θ = 1."),
    ],
    "mathematics/class-12": [
        ("Calculus", "What is ∫(1/x) dx?", ["x + C", "ln|x| + C", "1/x² + C", "eˣ + C"], "B",
         "The integral of 1/x is the natural logarithm of the absolute value of x, plus a constant."),
        ("Calculus", "What is the derivative of eˣ?", ["eˣ", "xeˣ", "1/x", "ln x"], "A",
         "The exponential function eˣ is its own derivative."),
    ],
    "mathematics/maths-2": [
        ("Algebra", "What is the determinant of the matrix [[a, b], [c, d]]?", ["ab − cd", "ad − bc", "ac − bd", "a + d"], "B",
         "For a 2×2 matrix, the determinant is ad − bc."),
        ("Calculus", "What is the value of lim(x→0) sin(x)/x?", ["0", "1", "∞", "Undefined"], "B",
         "This standard limit equals 1, which underpins the derivative of sine."),
    ],
    "mathematics/discrete-mathematics": [
        ("Logic", "How many rows does a truth table for n propositions have?", ["n", "2n", "n²", "2ⁿ"], "D",
         "Each proposition can be true or false, so n propositions produce 2ⁿ rows."),
        ("Logic", "How many edges does the complete graph Kₙ have?", ["n", "n − 1", "n(n − 1)/2", "n²"], "C",
         "Every pair of distinct vertices is connected, giving n(n − 1)/2 edges."),
    ],
    "mathematics/maths-3": [
        ("Calculus", "What is the Laplace transform of the constant function 1?", ["1", "1/s", "s", "e⁻ˢ"], "B",
         "The Laplace transform of 1 is 1/s for s > 0."),
        ("Calculus", "A Fourier series with period 2π uses functions with what period?", ["π", "2π", "4π", "1"], "B",
         "The basis sine and cosine functions repeat every 2π, matching the series period."),
    ],
    "mathematics/basic-mathematics": [
        ("Algebra", "What is 15% of 200?", ["15", "20", "30", "45"], "C",
         "15% of 200 is 0.15 × 200 = 30."),
        ("Algebra", "What is the least common multiple of 4 and 6?", ["6", "8", "12", "24"], "C",
         "The smallest positive number divisible by both 4 and 6 is 12."),
    ],
    "dsa/basic": [
        ("Arrays", "Which data structure follows First-In-First-Out order?", ["Stack", "Queue", "Tree", "Graph"], "B",
         "A queue removes elements in the same order they were added."),
        ("Arrays", "What is the index of the first element in a typical array?", ["1", "0", "-1", "Depends on the compiler"], "B",
         "Most programming languages, including Python, C++, Java and C, use zero-based indexing."),
    ],
    "dsa/average": [
        ("Searching", "What is the time complexity of binary search on a sorted array?", ["O(1)", "O(log n)", "O(n)", "O(n²)"], "B",
         "Binary search halves the remaining search space at every step."),
        ("Arrays", "Which data structure follows Last-In-First-Out order?", ["Queue", "Stack", "Linked list", "Heap"], "B",
         "A stack removes the most recently added element first."),
    ],
    "dsa/hard": [
        ("Sorting", "What is the worst-case time complexity of quicksort?", ["O(n)", "O(n log n)", "O(n²)", "O(log n)"], "C",
         "With very unbalanced partitions, quicksort can degrade to O(n²)."),
        ("Algorithms", "What does Dijkstra's algorithm find?", ["The longest path in a graph", "The shortest path in a weighted graph", "A minimum spanning tree", "A topological ordering"], "B",
         "Dijkstra's algorithm computes shortest paths from a source when edge weights are non-negative."),
    ],
    "dsa/level-up": [
        ("Trees", "What property does an AVL tree maintain?", ["Each node has at most two children", "The tree is always complete", "Heights of sibling subtrees differ by at most one", "Keys are stored in an array"], "C",
         "An AVL tree is a self-balancing binary search tree with a balance factor of at most one."),
        ("Algorithms", "Dynamic programming is most useful when a problem has what?", ["No repeated work", "Overlapping subproblems", "Only one possible answer", "No recursion"], "B",
         "Dynamic programming stores results of overlapping subproblems to avoid recomputation."),
    ],
    "dsa/problem-solving": [
        ("Algorithms", "What is the brute-force time complexity of the two-sum problem on n numbers?", ["O(1)", "O(log n)", "O(n)", "O(n²)"], "D",
         "Checking every pair of numbers takes O(n²) time."),
        ("Algorithms", "Which data structure does breadth-first search use?", ["Stack", "Queue", "Priority queue", "Hash set"], "B",
         "BFS explores nodes level by level using a queue."),
    ],
    "python/basic": [
        ("Syntax", "What does print(\"Hi\") display?", ["Hi", "\"Hi\"", "print", "Nothing"], "A",
         "print outputs the text inside the quotes without the quotes."),
        ("Lists", "Which literal creates a Python list?", ["(1, 2, 3)", "{1, 2, 3}", "[1, 2, 3]", "<1, 2, 3>"], "C",
         "Square brackets create a list; parentheses create a tuple and braces create a set or dictionary."),
    ],
    "python/average": [
        ("Lists", "What is the result of len([1, 2, 3])?", ["2", "3", "4", "An error"], "B",
         "len returns the number of items in the list, which is 3."),
        ("Dictionaries", "How do you read the value stored under the key \"name\" in a dictionary d?", ["d.name", "d[\"name\"]", "d(name)", "d->name"], "B",
         "Dictionary values are accessed with square brackets and the key."),
    ],
    "python/hard": [
        ("Functions", "What is [x * x for x in range(3)]?", ["[1, 4, 9]", "[0, 1, 4]", "[0, 1, 2]", "[1, 2, 3]"], "B",
         "range(3) produces 0, 1 and 2, whose squares are 0, 1 and 4."),
        ("Functions", "Why should mutable default arguments be avoided?", ["They are shared across calls", "They cannot be changed", "They are always None", "They cause syntax errors"], "A",
         "Default arguments are evaluated once, so a mutable default can be shared between calls."),
    ],
    "python/level-up": [
        ("Problem Solving", "What is the main advantage of a generator?", ["It stores every result in memory", "It produces values lazily", "It runs faster than any loop", "It automatically sorts data"], "B",
         "Generators yield values one at a time, which saves memory for large sequences."),
        ("Functions", "What does a decorator do?", ["Deletes a function", "Wraps a function with extra behaviour", "Converts a function to a list", "Stops a function from running"], "B",
         "A decorator takes a function and returns a wrapped version with added behaviour."),
    ],
    "python/problem-solving": [
        ("Problem Solving", "Which standard library tool is best for counting item frequencies?", ["collections.Counter", "random.shuffle", "math.sqrt", "pathlib.Path"], "A",
         "Counter counts hashable items and returns their frequencies."),
        ("Lists", "Which slice reverses a string s?", ["s[::]", "s[::-1]", "s[1:]", "s[-1]"], "B",
         "A step of -1 walks the string backwards, producing a reversed copy."),
    ],
    "cpp/basic": [
        ("Syntax", "Which header is needed for std::cout?", ["<string>", "<iostream>", "<vector>", "<cmath>"], "B",
         "std::cout is declared in the <iostream> header."),
        ("Syntax", "Which character ends most C++ statements?", ["Colon", "Comma", "Semicolon", "Period"], "C",
         "C++ statements are normally terminated with a semicolon."),
    ],
    "cpp/average": [
        ("STL", "Which header provides std::vector?", ["<array>", "<vector>", "<list>", "<map>"], "B",
         "The std::vector container is declared in <vector>."),
        ("Syntax", "What is a C++ reference?", ["A copy of a value", "An alias for an existing object", "A null pointer", "A new memory block"], "B",
         "A reference is another name for an existing object and must be initialized."),
    ],
    "cpp/hard": [
        ("Pointers", "What does the * operator do when applied to a pointer?", ["Takes an address", "Dereferences the pointer", "Multiplies two pointers", "Deletes the pointer"], "B",
         "Applying * to a pointer accesses the value stored at the pointed-to address."),
        ("Classes", "What enables runtime polymorphism in C++?", ["Virtual functions", "Namespaces", "Templates only", "Macros"], "A",
         "Virtual functions let a base-class pointer call the derived-class implementation at runtime."),
    ],
    "cpp/level-up": [
        ("Classes", "What does RAII stand for?", ["Resource Acquisition Is Initialization", "Random Access Is Immediate", "Reference Allocation Is Internal", "Runtime Array Indexing"], "A",
         "RAII ties resource lifetime to object lifetime, releasing resources in destructors."),
        ("Pointers", "Which smart pointer expresses exclusive ownership?", ["std::weak_ptr", "std::shared_ptr", "std::unique_ptr", "std::auto_ptr"], "C",
         "std::unique_ptr owns its object exclusively and cannot be copied, only moved."),
    ],
    "cpp/problem-solving": [
        ("Algorithms", "Which algorithm requires a sorted array?", ["Linear search", "Binary search", "Bubble sort", "Linked-list traversal"], "B",
         "Binary search repeatedly halves a sorted search range."),
        ("STL", "What is the average lookup complexity of std::unordered_map?", ["O(1)", "O(log n)", "O(n)", "O(n²)"], "A",
         "A hash-based unordered_map provides average constant-time lookup."),
    ],
    "java/basic": [
        ("Syntax", "Which method is the entry point of a Java program?", ["start()", "run()", "main()", "init()"], "C",
         "Execution begins in the static main method with a String[] parameter."),
        ("Syntax", "Which type stores text in Java?", ["int", "char", "String", "boolean"], "C",
         "String represents a sequence of characters in Java."),
    ],
    "java/average": [
        ("Collections", "Which class implements a resizable array in Java?", ["ArrayList", "HashMap", "HashSet", "LinkedList"], "A",
         "ArrayList is a resizable-array implementation of the List interface."),
        ("Objects", "Which keyword declares an interface in Java?", ["class", "interface", "extends", "implements"], "B",
         "The interface keyword declares an interface; classes use implements to adopt it."),
    ],
    "java/hard": [
        ("Exceptions", "Which block handles an exception in Java?", ["try", "catch", "finally", "throw"], "B",
         "A catch block receives and handles an exception thrown inside a try block."),
        ("Collections", "Which Java collection stores key-value pairs?", ["ArrayList", "HashSet", "HashMap", "LinkedList"], "C",
         "HashMap maps unique keys to values."),
    ],
    "java/level-up": [
        ("Objects", "How is memory for Java objects usually reclaimed?", ["Manually with free()", "Automatically by the garbage collector", "By restarting the JVM", "By deleting the class"], "B",
         "The JVM garbage collector reclaims unreachable objects automatically."),
        ("Exceptions", "What does the synchronized keyword help with?", ["File compression", "Thread safety", "Faster compilation", "Memory allocation"], "B",
         "synchronized controls access to shared code so only one thread enters at a time."),
    ],
    "java/problem-solving": [
        ("Syntax", "Which class is preferred for many string concatenations?", ["String", "StringBuilder", "StringReader", "Character"], "B",
         "StringBuilder avoids creating many intermediate String objects."),
        ("Collections", "Which collection stores unique elements?", ["ArrayList", "HashSet", "LinkedList", "Vector"], "B",
         "A Set stores each element at most once; HashSet is a common implementation."),
    ],
}

# ----------------------------------------------------------------------
# Extended bank
#
# The original curated questions above are topped up with the additional
# batches below so every subject/level pair has a full 15-question session
# even when no AI provider is configured. The split keeps the files readable
# while still exposing a single ``SAMPLE_QUESTIONS`` mapping to the seeder.
# ----------------------------------------------------------------------
from .sample_extra_programming import EXTRA_PROGRAMMING_QUESTIONS  # noqa: E402
from .sample_extra_science import EXTRA_SCIENCE_QUESTIONS  # noqa: E402


def _merge_extra_questions(*batches):
    for batch in batches:
        for key, items in batch.items():
            SAMPLE_QUESTIONS.setdefault(key, []).extend(items)


_merge_extra_questions(EXTRA_SCIENCE_QUESTIONS, EXTRA_PROGRAMMING_QUESTIONS)
