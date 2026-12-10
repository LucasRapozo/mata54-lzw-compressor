.PHONY: all test benchmark clean

all:
	chmod +x lzw_tool

test: all
	python3 -m unittest discover -s tests -p "test_*.py" -v

benchmark: all
	python3 tests/benchmark.py

clean:
	rm -rf __pycache__ src/__pycache__ tests/__pycache__ .pytest_cache
	rm -f *.lzw *.out *.tmp
