# Verify the release gates in the parsed GitHub workflow before inspecting scripts.
require 'yaml'
workflow = YAML.safe_load(File.read('.github/workflows/release.yml'))
events = workflow.fetch('on') { workflow.fetch(true) }
abort 'main and pull request checks required' unless events.key?('pull_request') && events.dig('push', 'branches') == ['main']
jobs = workflow.fetch('jobs')
abort 'missing unit test job' unless jobs.fetch('tests').fetch('steps').any? { |step| step.fetch('run', '').include?('unittest') }
stage = jobs.fetch('staging')
abort 'deployment must require passing tests and staging environment' unless stage['needs'] == 'tests' && stage['environment'] == 'staging'
abort 'must restrict deployment to main' unless stage.fetch('if').include?('refs/heads/main')
abort 'invalid shell entry point' unless system('bash', '-n', 'stage.sh')
puts 'Release triggers, test dependency, environment, main restriction and shell syntax passed.'
