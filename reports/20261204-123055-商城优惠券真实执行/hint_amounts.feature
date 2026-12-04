@applying_promotion_coupon
Feature: Coupon after product discount

    @api
    Scenario: translated
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$100.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$75.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$70.00"

    @api
    Scenario: threshold_only
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$100.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$90.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$80.00"

    @api
    Scenario: hint-1
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$25.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$22.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$20.00"

    @api
    Scenario: hint-2
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$25.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$20.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$20.00"

    @api
    Scenario: hint-3
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$25.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$20.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$20.00"

    @api
    Scenario: hint-4
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$25.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$20.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$20.00"

    @api
    Scenario: hint-5
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$25.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$22.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$20.00"

    @api
    Scenario: hint-6
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$25.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$21.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$20.00"
