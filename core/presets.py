"""Predefined extraction schemas and target definitions for selectable features."""

from __future__ import annotations

from enum import Enum
from typing import Any, List

from pydantic import BaseModel, Field


class FeatureTarget(str, Enum):
    """Selectable extraction target modules."""
    PROVIDERS = "providers"
    FAQS = "faqs"
    CATEGORIES = "categories"
    PRICING = "pricing"
    CONTACTS = "contacts"
    REVIEWS = "reviews"
    CUSTOM = "custom"
    PAGE_INDEX = "page_index"


# =====================================================================
# Pydantic Schemas for each Feature Target
# =====================================================================

class ProviderRecord(BaseModel):
    """Represents identifiable entities: doctors, products, services, companies, plans, facilities."""
    entity_id: str = Field(..., description="Unique slug or identifier (e.g. ent_1, dr-smith, plan-gold)")
    entity_type: str = Field(..., description="Entity classification (e.g. Doctor, Product, Service, Facility, Company, Plan)")
    name: str = Field(..., description="Display name of the entity or offering")
    description: str = Field(default="", description="Detailed summary or overview of the entity")
    specialization_or_category: str = Field(default="", description="Related department, discipline, or category")
    location: str = Field(default="", description="Physical location, branch, clinic, or service region")
    contact_details: str = Field(default="", description="Direct phone numbers, emails, or booking links")
    availability: str = Field(default="", description="Working hours, consultation timings, or stock status")
    price_display: str = Field(default="", description="Exact price string or range if mentioned (e.g. '$49/mo', 'Free')")
    currency: str = Field(default="", description="Currency symbol or code (e.g. USD, SAR, EUR, INR)")
    entity_url: str = Field(default="", description="Link to the specific entity/product/profile page if present")
    image_url: str = Field(default="", description="URL of main thumbnail or portrait image")
    source_url: str = Field(default="", description="URL of the page where this entity was found")
    notes: str = Field(default="", description="Important qualifiers, disclaimers, or extra details")


class ProvidersList(BaseModel):
    items: List[ProviderRecord] = Field(default_factory=list)


class FAQRecord(BaseModel):
    """Represents explicit and derived frequently asked questions and knowledge items."""
    faq_id: str = Field(..., description="Unique identifier (e.g. faq_1, faq_2)")
    category: str = Field(default="General", description="FAQ group/topic (e.g. Billing, Eligibility, Procedures, Support)")
    question: str = Field(..., description="The question asked")
    answer: str = Field(..., description="Clear, authoritative answer supported by the page text")
    faq_type: str = Field(default="explicit", description="'explicit' if found as FAQ/Q&A on page, 'derived' if synthesized from factual body text")
    related_entity: str = Field(default="", description="Associated product, department, or service name")
    source_evidence: str = Field(default="", description="Exact quotation or evidence excerpt from the source text")
    source_url: str = Field(default="", description="URL where this fact was found")


class FAQsList(BaseModel):
    items: List[FAQRecord] = Field(default_factory=list)


class SpecializationRecord(BaseModel):
    """Represents taxonomy, departments, categories, specialties, or topic trees."""
    specialization_id: str = Field(..., description="Unique identifier (e.g. spec_cardiology, cat_electronics)")
    name: str = Field(..., description="Name of category, department, or discipline")
    type: str = Field(default="Category", description="Classification level (e.g. Department, Category, Sub-category, Specialty)")
    description: str = Field(default="", description="Summary of what this specialization covers")
    parent_category: str = Field(default="", description="Parent category or department if hierarchical")
    source_url: str = Field(default="", description="URL where this taxonomy item appeared")


class SpecializationsList(BaseModel):
    items: List[SpecializationRecord] = Field(default_factory=list)


class PricingPlanRecord(BaseModel):
    """Represents plans, pricing tiers, health packages, or fee structures."""
    plan_id: str = Field(..., description="Unique plan identifier (e.g. plan_basic, pkg_executive)")
    plan_name: str = Field(..., description="Commercial name of the plan or package")
    price: str = Field(..., description="Cost figure (e.g. '$29', 'SAR 1500', 'Custom')")
    billing_cycle: str = Field(default="monthly", description="Billing cadence (monthly, annual, one-time, per visit)")
    features_included: str = Field(default="", description="Key features, inclusions, or covered services")
    target_audience: str = Field(default="", description="Ideal for (e.g. Individuals, Enterprise, Senior citizens)")
    discount_or_promotion: str = Field(default="", description="Special discount, trial period, or coupon mention")
    source_url: str = Field(default="", description="URL where this pricing was found")


class PricingPlansList(BaseModel):
    items: List[PricingPlanRecord] = Field(default_factory=list)


class ContactLocationRecord(BaseModel):
    """Represents branch locations, headquarters, departments, phone numbers, and emergency contacts."""
    location_id: str = Field(..., description="Unique location identifier")
    branch_or_department_name: str = Field(..., description="Name of facility, office, branch, or desk")
    address: str = Field(default="", description="Full physical street address")
    city_or_region: str = Field(default="", description="City, state, or geographic region")
    phone_numbers: str = Field(default="", description="Phone, mobile, or hotline numbers")
    emails: str = Field(default="", description="Contact or inquiry email addresses")
    operating_hours: str = Field(default="", description="Business days and hours of operation")
    emergency_or_support_line: str = Field(default="", description="Dedicated 24/7 or emergency contact if any")
    map_or_directions_url: str = Field(default="", description="Google Maps or directions link")
    source_url: str = Field(default="", description="URL where contact details were listed")


class ContactsList(BaseModel):
    items: List[ContactLocationRecord] = Field(default_factory=list)


class ReviewRecord(BaseModel):
    """Represents customer reviews, testimonials, ratings, and social proof."""
    review_id: str = Field(..., description="Unique review identifier")
    author: str = Field(default="Anonymous", description="Name or handle of reviewer/client")
    rating: str = Field(default="", description="Score or stars (e.g. '5/5', '4.8')")
    title: str = Field(default="", description="Review headline or summary")
    comment: str = Field(..., description="Full text of the review/testimonial")
    date: str = Field(default="", description="Publication date of review if present")
    verified: str = Field(default="", description="Verified buyer / patient / client status")
    source_url: str = Field(default="", description="Source page URL")


class ReviewsList(BaseModel):
    items: List[ReviewRecord] = Field(default_factory=list)


class CustomRecord(BaseModel):
    """Represents custom extracted structured rows derived from user prompt."""
    record_id: str = Field(..., description="Unique identifier for this record")
    title: str = Field(..., description="Primary label, title, or name")
    category: str = Field(default="", description="Classification or group")
    details: str = Field(..., description="Primary content or extracted facts")
    attributes: dict[str, Any] = Field(default_factory=dict, description="Key-value pairs of extracted attributes")
    source_url: str = Field(default="", description="Source page URL")


class CustomRecordsList(BaseModel):
    items: List[CustomRecord] = Field(default_factory=list)


class PageIndexRecord(BaseModel):
    """Website page inventory and crawler audit log."""
    url: str
    title: str
    status_code: int = 200
    word_count: int = 0
    content_summary: str = ""
    discovered_links_count: int = 0


# =====================================================================
# Preset Metadata Dictionary for UI and Execution
# =====================================================================

TARGET_PRESETS = {
    FeatureTarget.PROVIDERS: {
        "title": "🏢 Providers & Entities",
        "description": "Doctors, Products, Services, Companies, Facilities, Insurance Plans with pricing & contact details.",
        "sheet_name": "Providers_Directory",
        "file_name": "providers.xlsx",
        "model": ProvidersList,
        "default_enabled": True,
        "prompt_instruction": "Extract all identifiable entities (doctors, products, services, companies, plans, or facilities). Capture names, descriptions, contacts, prices, and locations."
    },
    FeatureTarget.FAQS: {
        "title": "❓ FAQs & Knowledge Base",
        "description": "Explicit FAQ accordions + derived factual Q&A with exact source evidence text.",
        "sheet_name": "FAQs_Knowledge_Base",
        "file_name": "faq.xlsx",
        "model": FAQsList,
        "default_enabled": True,
        "prompt_instruction": "Extract all explicit FAQs and derive essential Q&As about policies, processes, pricing, eligibility, and service details. Provide verbatim evidence quotes."
    },
    FeatureTarget.CATEGORIES: {
        "title": "🏷️ Categories & Taxonomy",
        "description": "Departments, medical specialties, product categories, disciplines, and topic hierarchies.",
        "sheet_name": "Categories_Specializations",
        "file_name": "categories.xlsx",
        "model": SpecializationsList,
        "default_enabled": True,
        "prompt_instruction": "Extract the website's complete category taxonomy, departments, specialties, and hierarchical classifications."
    },
    FeatureTarget.PRICING: {
        "title": "💰 Pricing, Plans & Packages",
        "description": "Commercial pricing tables, health packages, subscription tiers, and discounts.",
        "sheet_name": "Pricing_and_Plans",
        "file_name": "pricing.xlsx",
        "model": PricingPlansList,
        "default_enabled": False,
        "prompt_instruction": "Extract all pricing packages, subscription tiers, bundles, discounts, billing frequencies, and included features."
    },
    FeatureTarget.CONTACTS: {
        "title": "📍 Contacts & Locations",
        "description": "Branch offices, clinic locations, addresses, phone numbers, emails, and operating hours.",
        "sheet_name": "Contacts_and_Locations",
        "file_name": "contacts.xlsx",
        "model": ContactsList,
        "default_enabled": False,
        "prompt_instruction": "Extract all physical addresses, branch locations, departments, phone numbers, email addresses, and operating hours."
    },
    FeatureTarget.REVIEWS: {
        "title": "⭐ Reviews & Testimonials",
        "description": "Customer feedback, ratings, client testimonials, and patient experiences.",
        "sheet_name": "Reviews_and_Feedback",
        "file_name": "reviews.xlsx",
        "model": ReviewsList,
        "default_enabled": False,
        "prompt_instruction": "Extract all customer reviews, ratings, testimonials, author names, and quotes."
    },
    FeatureTarget.CUSTOM: {
        "title": "🎯 Custom Extraction",
        "description": "Extract specific fields guided purely by your custom prompt instructions.",
        "sheet_name": "Custom_Extraction",
        "file_name": "custom.xlsx",
        "model": CustomRecordsList,
        "default_enabled": True,
        "prompt_instruction": "Extract data according to the custom user prompt instructions."
    },
    FeatureTarget.PAGE_INDEX: {
        "title": "📋 Crawled Pages Audit",
        "description": "Full inventory of crawled pages, HTTP status, word counts, and page summaries.",
        "sheet_name": "Crawled_Pages_Index",
        "file_name": "pages_index.xlsx",
        "model": None,  # Directly filled from crawler
        "default_enabled": True,
        "prompt_instruction": "System generated page summary index."
    }
}
