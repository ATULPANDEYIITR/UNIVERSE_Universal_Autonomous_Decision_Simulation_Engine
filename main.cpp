#include <algorithm>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <limits>
#include <random>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace {

constexpr double kNormalCvar95Multiplier = 2.0627128075074257;

struct Alternative {
    std::string name;
    double expected_value;
    double volatility;
};

struct Agent {
    std::string name;
    std::string strategy;
    double risk_factor;
};

struct AgentResult {
    std::string name;
    std::string strategy;
    double average_reward{};
    double standard_deviation{};
    double average_regret{};
    double optimal_rate{};
};

struct SimulationResult {
    double oracle_average{};
    std::vector<AgentResult> agents;
};

const std::vector<Alternative>& alternatives() {
    static const std::vector<Alternative> values{
        {"Capital preservation", 5.2, 1.1},
        {"Balanced growth", 8.4, 3.0},
        {"High-growth strategy", 11.2, 6.8},
        {"Frontier opportunity", 12.1, 10.5},
    };
    return values;
}

const std::vector<Agent>& agents() {
    static const std::vector<Agent> values{
        {"Expected-value analyst", "expected_value", 1.0},
        {"Risk-controlled planner", "risk_averse", 1.0},
        {"Opportunity seeker", "risk_seeking", 0.55},
        {"Downside-aware planner", "lower_confidence", 1.0},
        {"CVaR-robust planner", "cvar_robust", 1.0},
        {"Random benchmark", "random", 0.0},
    };
    return values;
}

double policy_score(const Agent& agent, const Alternative& option) {
    if (agent.strategy == "expected_value") return option.expected_value;
    if (agent.strategy == "risk_averse") {
        return option.expected_value - agent.risk_factor * option.volatility;
    }
    if (agent.strategy == "risk_seeking") {
        return option.expected_value + agent.risk_factor * option.volatility;
    }
    if (agent.strategy == "cvar_robust") {
        return option.expected_value -
            agent.risk_factor * kNormalCvar95Multiplier * option.volatility;
    }
    return option.expected_value - 1.645 * agent.risk_factor * option.volatility;
}

std::size_t choose_option(const Agent& agent, std::mt19937_64& policy_generator) {
    const auto& options = alternatives();
    if (agent.strategy == "random") {
        std::uniform_int_distribution<std::size_t> distribution(0, options.size() - 1);
        return distribution(policy_generator);
    }
    std::size_t best = 0;
    double best_score = policy_score(agent, options.front());
    for (std::size_t index = 1; index < options.size(); ++index) {
        const double score = policy_score(agent, options[index]);
        if (score > best_score) {
            best = index;
            best_score = score;
        }
    }
    return best;
}

SimulationResult simulate(std::uint64_t seed, std::size_t iterations) {
    if (iterations == 0 || iterations > 1'000'000) {
        throw std::invalid_argument("iterations must be between 1 and 1000000");
    }

    std::mt19937_64 generator(seed);
    std::vector<std::normal_distribution<double>> distributions;
    distributions.reserve(alternatives().size());
    for (const auto& option : alternatives()) {
        distributions.emplace_back(option.expected_value, option.volatility);
    }

    const auto& policies = agents();
    std::vector<std::mt19937_64> policy_generators;
    policy_generators.reserve(policies.size());
    for (std::size_t index = 0; index < policies.size(); ++index) {
        policy_generators.emplace_back(seed + (index + 1U) * UINT64_C(0x9E3779B97F4A7C15));
    }

    std::vector<double> totals(policies.size(), 0.0);
    std::vector<double> squared_totals(policies.size(), 0.0);
    std::vector<double> regrets(policies.size(), 0.0);
    std::vector<std::size_t> optimal_counts(policies.size(), 0);
    double oracle_total = 0.0;

    for (std::size_t run = 0; run < iterations; ++run) {
        std::vector<double> outcomes;
        outcomes.reserve(distributions.size());
        for (auto& distribution : distributions) {
            outcomes.push_back(distribution(generator));
        }
        const auto oracle = static_cast<std::size_t>(
            std::distance(outcomes.begin(), std::max_element(outcomes.begin(), outcomes.end())));
        oracle_total += outcomes[oracle];

        for (std::size_t index = 0; index < policies.size(); ++index) {
            const auto choice = choose_option(policies[index], policy_generators[index]);
            const double reward = outcomes[choice];
            totals[index] += reward;
            squared_totals[index] += reward * reward;
            regrets[index] += outcomes[oracle] - reward;
            optimal_counts[index] += reward == outcomes[oracle] ? 1U : 0U;
        }
    }

    SimulationResult result;
    result.oracle_average = oracle_total / static_cast<double>(iterations);
    result.agents.reserve(policies.size());
    for (std::size_t index = 0; index < policies.size(); ++index) {
        const double count = static_cast<double>(iterations);
        const double mean = totals[index] / count;
        const double variance = std::max(0.0, squared_totals[index] / count - mean * mean);
        result.agents.push_back({
            policies[index].name,
            policies[index].strategy,
            mean,
            std::sqrt(variance),
            regrets[index] / count,
            static_cast<double>(optimal_counts[index]) / count,
        });
    }
    std::stable_sort(result.agents.begin(), result.agents.end(),
        [](const AgentResult& left, const AgentResult& right) {
            if (left.average_reward != right.average_reward) {
                return left.average_reward > right.average_reward;
            }
            return left.average_regret < right.average_regret;
        });
    return result;
}

template <typename Integer>
Integer parse_integer(std::string_view value, const std::string& label) {
    Integer parsed{};
    const auto* begin = value.data();
    const auto* end = begin + value.size();
    const auto result = std::from_chars(begin, end, parsed);
    if (result.ec != std::errc{} || result.ptr != end) {
        throw std::invalid_argument(label + " must be a valid integer");
    }
    return parsed;
}

void print_usage(const char* executable) {
    std::cout << "UNIVERSE native decision simulator\\n\\n"
              << "Usage: " << executable << " [--iterations N] [--seed N]\\n"
              << "       " << executable << " --self-test\\n"
              << "       " << executable << " --help\\n\\n"
              << "Options:\\n"
              << "  --iterations N  Number of Monte Carlo runs (1..1000000, default 10000)\\n"
              << "  --seed N        Unsigned 64-bit random seed (default 42)\\n"
              << "  --self-test     Run the native reproducibility smoke test\\n";
}

int self_test() {
    const auto first = simulate(42, 500);
    const auto second = simulate(42, 500);
    if (first.agents.size() != second.agents.size() ||
        first.oracle_average != second.oracle_average) {
        throw std::runtime_error("fixed-seed simulation was not reproducible");
    }
    for (std::size_t index = 0; index < first.agents.size(); ++index) {
        if (first.agents[index].average_reward != second.agents[index].average_reward) {
            throw std::runtime_error("agent result changed for the same seed");
        }
    }
    std::cout << "Native smoke test passed: fixed-seed results are reproducible.\\n";
    return 0;
}

}  // namespace

int main(int argc, char* argv[]) {
    try {
        std::size_t iterations = 10'000;
        std::uint64_t seed = 42;
        bool self_test_requested = false;
        for (int index = 1; index < argc; ++index) {
            const std::string_view argument(argv[index]);
            if (argument == "--help" || argument == "-h") {
                print_usage(argv[0]);
                return 0;
            }
            if (argument == "--self-test") {
                self_test_requested = true;
                continue;
            }
            if (argument == "--iterations" || argument == "--seed") {
                if (index + 1 >= argc) {
                    throw std::invalid_argument(std::string(argument) + " requires a value");
                }
                const std::string_view value(argv[++index]);
                if (argument == "--iterations") {
                    const auto parsed = parse_integer<std::uint64_t>(value, "iterations");
                    if (parsed > static_cast<std::uint64_t>(std::numeric_limits<std::size_t>::max())) {
                        throw std::invalid_argument("iterations is outside the supported range");
                    }
                    iterations = static_cast<std::size_t>(parsed);
                } else {
                    seed = parse_integer<std::uint64_t>(value, "seed");
                }
                continue;
            }
            throw std::invalid_argument("unknown option: " + std::string(argument));
        }
        if (self_test_requested) return self_test();

        const auto result = simulate(seed, iterations);
        std::cout << "UNIVERSE | Native Monte Carlo Benchmark\\n"
                  << "Iterations: " << iterations << "  |  Seed: " << seed << "\\n"
                  << "Mean oracle reward: " << std::fixed << std::setprecision(3)
                  << result.oracle_average << "\\n\\n"
                  << std::left << std::setw(28) << "AGENT"
                  << std::setw(19) << "STRATEGY"
                  << std::right << std::setw(13) << "MEAN REWARD"
                  << std::setw(13) << "AVG REGRET"
                  << std::setw(12) << "OPTIMAL" << '\\n'
                  << std::string(85, '-') << '\\n';
        for (const auto& agent : result.agents) {
            std::cout << std::left << std::setw(28) << agent.name
                      << std::setw(19) << agent.strategy
                      << std::right << std::setw(13) << agent.average_reward
                      << std::setw(13) << agent.average_regret
                      << std::setw(11) << agent.optimal_rate * 100.0 << "%\\n";
        }
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "error: " << error.what() << '\\n';
        return 2;
    }
}
