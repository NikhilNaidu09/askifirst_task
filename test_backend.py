import unittest
from app import extract_memory

class TestMemoryExtraction(unittest.TestCase):
    def test_facts_extraction(self):
        # 1. Statements containing target keywords should be extracted
        self.assertIn("I am suffering from fever.", extract_memory("I am suffering from fever."))
        self.assertIn("My favorite language is Python.", extract_memory("My favorite language is Python."))
        self.assertIn("I live in Hyderabad.", extract_memory("I live in Hyderabad."))
        self.assertIn("I like Java.", extract_memory("I like Java."))
        self.assertIn("My name is Nikhil.", extract_memory("My name is Nikhil."))
        
        # 2. Short filler statements and conversational starters should NOT be extracted
        self.assertEqual(extract_memory("Hi"), [])
        self.assertEqual(extract_memory("Hello"), [])
        self.assertEqual(extract_memory("Thanks"), [])
        self.assertEqual(extract_memory("Okay"), [])
        self.assertEqual(extract_memory("yes"), [])
        self.assertEqual(extract_memory("good morning"), [])

        # 3. Questions should NOT be extracted as facts
        self.assertEqual(extract_memory("What health issue did I mention earlier?"), [])
        self.assertEqual(extract_memory("Do I like Java?"), [])

        # 4. Mixed sentence extraction (extract only the fact sentence)
        mixed_input = "Hello! My name is Nikhil. I live in Hyderabad. Do you like Java?"
        extracted = extract_memory(mixed_input)
        self.assertEqual(len(extracted), 2)
        self.assertIn("My name is Nikhil.", extracted)
        self.assertIn("I live in Hyderabad.", extracted)

        # 5. Greeting prepended to fact (like "hi my self nikhil")
        self.assertIn("my self nikhil", extract_memory("hi my self nikhil"))
        self.assertIn("I live in Hyderabad.", extract_memory("Hello! I live in Hyderabad."))
        
        # 6. Question starters without question marks
        self.assertEqual(extract_memory("what is my name"), [])
        self.assertEqual(extract_memory("tell me what my name is"), [])

if __name__ == "__main__":
    unittest.main()
