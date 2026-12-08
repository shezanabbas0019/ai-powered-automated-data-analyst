
import React from "react";
import { motion } from "framer-motion";
import {
  ArrowUpRight,
  Sparkles,
  BarChart3,
  BrainCircuit,
  Database
} from "lucide-react";

import "./premiumHero.css";

export default function PremiumHero() {
  return (
    <section className="premium-hero">
      <div className="hero-glow hero-glow-one" />
      <div className="hero-glow hero-glow-two" />

      <motion.div
        className="hero-copy"
        initial={{ opacity: 0, y: 35 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.8 }}
      >
        <div className="hero-eyebrow">
          <Sparkles size={15} />
          INTELLIGENT DATA PLATFORM
        </div>

        <h1>
          Your Data.
          <br />
          <span>Your Intelligence.</span>
        </h1>

        <p>
          Transform raw datasets into powerful
          visualizations, predictive insights,
          and intelligent decisions.
        </p>

        <div className="hero-buttons">
          <a
            href="#upload"
            className="hero-primary"
          >
            Start Analyzing
            <ArrowUpRight size={18} />
          </a>

          <a
            href="#multi-column-charts"
            className="hero-secondary"
          >
            Explore Charts
          </a>
        </div>

        <div className="hero-features">
          <div>
            <Database size={19} />
            <span>Data Processing</span>
          </div>

          <div>
            <BarChart3 size={19} />
            <span>Visualization</span>
          </div>

          <div>
            <BrainCircuit size={19} />
            <span>AI & ML</span>
          </div>
        </div>
      </motion.div>

      <div className="hero-visual">
        <div className="orb-ring orb-ring-one" />
        <div className="orb-ring orb-ring-two" />

        <motion.div
          className="hero-orb"
          animate={{
            rotate: 360,
            y: [0, -14, 0]
          }}
          transition={{
            rotate: {
              duration: 32,
              repeat: Infinity,
              ease: "linear"
            },
            y: {
              duration: 5,
              repeat: Infinity,
              ease: "easeInOut"
            }
          }}
        >
          <div className="orb-inner" />
        </motion.div>

        <div className="orb-caption">
          <span className="live-dot" />
          INTELLIGENCE IN MOTION
        </div>
      </div>
    </section>
  );
}
