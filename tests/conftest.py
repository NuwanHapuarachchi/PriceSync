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
