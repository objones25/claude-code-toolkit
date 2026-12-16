from cart import average_price


def test_average_of_two():
    assert average_price([10, 20]) == 20.0


def test_average_of_one():
    assert average_price([7]) == 7.0
