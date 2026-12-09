# Monitoring and cost safeguards

This module provides optional AWS-native CloudWatch alarms, one dashboard, SNS email notifications, and an AWS Budgets monthly alert. Environment roots instantiate it only for `target = "aws"`; Floci uses the existing API and does not exercise these AWS monitoring/billing behaviors.

All paid features are opt-in. Use five-minute alarm periods unless one-minute response is needed. A budget sends notifications; it does not stop or cap spending. Activate the `Environment` cost allocation tag in the AWS Billing console before relying on the budget filter.

The EC2 status alarm relies on AWS EC2 group-level metric dimensions; verify data and alarm transitions in the target account before relying on it. SNS email subscriptions remain pending until each recipient confirms.
