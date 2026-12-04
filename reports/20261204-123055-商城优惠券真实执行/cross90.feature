@applying_promotion_coupon
Feature: Applying a coupon on an already discounted cart
    In order to have predictable discounts when several promotions apply
    As a Customer
    I want a coupon's items total rule to be evaluated against the price already reduced by other promotions

    Background:
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$100.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$90.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer

    @api @ui
    Scenario: cross90
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$80.00"
        And my discount should be "-$20.00"

