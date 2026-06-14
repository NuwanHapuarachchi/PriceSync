import sys
from pathlib import Path

# Add the workspace root directory to sys.path so pytest can resolve top-level packages
root_dir = Path(__file__).parent.parent
sys.path.insert(0, str(root_dir))

import pytest


@pytest.fixture
def sample_html_with_price() -> str:
    return """
    <html><body>
      <div class="price-current"><strong>$</strong>1,599.99</div>
      <button>Add to Cart</button>
      <span>Free Shipping</span>
    </body></html>
    """

