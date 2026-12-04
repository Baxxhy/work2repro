@applying_promotion_coupon
Feature: Black box threshold scenarios

    @api
    Scenario: single-1-1
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$20.00"
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$20.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$10.00"

    @api
    Scenario: single-1-2
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$25.00"
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$30.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$25.00"

    @api
    Scenario: single-1-3
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$30.00"
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$25.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$20.00"

    @api
    Scenario: single-2-1
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$20.00"
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$20.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$10.00"

    @api
    Scenario: single-2-2
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$25.00"
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$30.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$25.00"

    @api
    Scenario: single-2-3
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$30.00"
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$25.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$20.00"

    @api
    Scenario: single-3-1
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$20.00"
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$20.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$10.00"

    @api
    Scenario: single-3-2
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$25.00"
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$30.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$25.00"

    @api
    Scenario: single-3-3
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$30.00"
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$25.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$20.00"

    @api
    Scenario: stack-1-1
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$50.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$40.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$30.00"

    @api
    Scenario: stack-1-2
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$50.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$45.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$40.00"

    @api
    Scenario: stack-1-3
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$50.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$46.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$40.00"

    @api
    Scenario: stack-2-1
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$20.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$16.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$6.00"

    @api
    Scenario: stack-2-2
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
        Then my cart total should be "$10.00"

    @api
    Scenario: stack-2-3
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$30.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$25.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$24.00"

    @api
    Scenario: stack-3-1
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$20.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$16.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$6.00"

    @api
    Scenario: stack-3-2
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
        Then my cart total should be "$25.00"

    @api
    Scenario: stack-3-3
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$30.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$24.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$14.00"

    @api
    Scenario: single-0-1
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$100.00"
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$100.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$90.00"

    @api
    Scenario: single-0-2
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$100.00"
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$110.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$100.00"

    @api
    Scenario: stack-0-1
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$100.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$80.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$70.00"

    @api
    Scenario: stack-0-2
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
    Scenario: stack-0-3
        Given the store operates on a single channel in "United States"
        And the store has a product "PHP T-Shirt" priced at "$100.00"
        And there is a promotion "Automatic sale"
        And this promotion gives "20%" off on a "PHP T-Shirt" product
        And the store has promotion "Coupon sale" with coupon "STACK10"
        And this promotion gives "$10.00" discount to every order with items total at least "$110.00"
        And the store ships everywhere for Free
        And the store allows paying "Cash on Delivery"
        And I am a logged in customer
        Given I added product "PHP T-Shirt" to the cart
        And I applied the coupon with code "STACK10"
        When I check the details of my cart
        Then my cart total should be "$80.00"
