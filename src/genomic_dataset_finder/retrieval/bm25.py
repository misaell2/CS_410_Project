# BM25 retrieval implementation for the Genomic Dataset Finder
# Implements tokenization, corpus indexing, inverse document
# frequency (IDF), and BM25 document ranking from scratch
#
# Author: Misael Lazaro
#
# AI usage disclosure:
# ChatGPT was used to provide algorithm explanations/formulas, pseudocode, Python syntax examples
#  ,debugging assistance, and suggested test cases. The BM25 functions were implemented by Misael Lazaro, who is
# responsible for reviewing, testing, and validating the implementation


from collections import Counter
import math
import re

def tokenize(text: str) -> list[str]:
    """
    Input: str
    Output: lst[str]
    Example: tokenize("Hello world, how are you?")
        >>>>> ["hello", "world", "how" , "are" , "you"]

    """
    #Pseudocode(AI-chatGPT generated)
    # convert text to lowercase
    # extract individual words
    # return list of words
    if isinstance(text, str):
        lowercase = text.lower()
        list_of_words = []
        lowercase = re.split(r"""[,;.!?:()\[\]{}"'\s]+""", lowercase)
        for word in lowercase:
            if word == " " or word == "":
                continue
            else:
                list_of_words.append(word)
    else:
        raise TypeError("The input of tokenize must be a string")
    return list_of_words

def build_index(documents: list[str]) -> dict:
    """
    input: lst[str]
    output: dict{}
    Example: build_index(["Hello world", "hello morning", "hello sun", "good morning"])
        >>>>> {
        "number_of_documents": 4, 
        "average_length_of_document": 2, 
        "document_lengths": [2, 2, 2, 2],
        "term_frequencies": [
            {"hello": 1, "world":1}, {"hello": 1, "morning": 1}, {"hello": 1 , "sun": 1} {"good": 1, "morning": 1}],
        "document_frequencies" : { "hello": 3, "world": 1, "morning": 2, "good": 1, "sun": 1},
        }
    """
    # Pseudocode (AI-ChatGPT generated)
    # initialize document_lengths
    # Initialize term_frequencies
    # Initialize document_frequencies
    #
    # N = total number of documents
    #
    # For each document:
    #     tokenize document's search_text
    #     Store document length
    #     Count occurrences of each term
    #     Store term frequencies for this document
    #
    #     for each unique term in document:
    #         increment document frequency of term by 1
    #
    # calculate average document length
    # Store all calculated statistics
    
    if not isinstance(documents, list):
        raise TypeError("The document used is not a list")

    document_lenghts = []
    term_frequencies = []
    document_frequencies = Counter() 

    number_of_documents = len(documents)

    
    for document in documents:
        tokens = tokenize(document)
        document_length = len(tokens)
        document_lenghts.append(document_length)
        number_of_words = Counter(tokens) 
        term_frequencies.append(number_of_words)

        unique_words = set(tokens)

        document_frequencies.update(unique_words) 
        

    total = 0
    for number in document_lenghts:
        total += number

    if number_of_documents == 0:
        average_length_of_document = 0.0
    else:
        average_length_of_document = total / number_of_documents

                        
    final_dictionary = {}
    final_dictionary["number_of_documents"] = number_of_documents
    final_dictionary["document_lengths"] = document_lenghts
    final_dictionary["average_length_of_document"] = average_length_of_document
    final_dictionary["term_frequencies"] = term_frequencies
    final_dictionary["document_frequencies"] = dict(document_frequencies) 

    return final_dictionary


def calculate_idf(term: str, document_frequencies: dict, N: int) -> float:
    """
    Input: term (str), document_frequencies (dict), and N (int) which is the total number of documents
    Output: IDF (float)
    
    Example: calculate_idf("cancer", {{"human":2},{"cancer":3},{"rat":1},{"mouse":1}}, 5)
        >>>>> 0.538996500732
    """
    # Pseudocode(AI-ChatGPT generated)
    #
    # Get document frequency of term
    # Apply IDF formula
    # Return IDF

    Number_of_term_appearance = document_frequencies.get(term, 0)
    numerator = N - Number_of_term_appearance + 0.5
    denominator = Number_of_term_appearance + 0.5
    IDF_result = math.log(1 + (numerator/denominator))
    return IDF_result

def bm25search(query: str, index: dict, top_k: int = 10, k1: float = 1.5, b: float = 0.75) -> list:
    """
    input: query(string), index(dictionary), top_k(integer), k1(float), b(float)
    output: top_k_score and document position (list)
    
    Example:
    index = build_index(["human cancer", "Mouse liver"]) 
    search("cancer", index, top_k=2)
        >>>>> [[0, 0.693147], [1, 0]]

    """
    # Pseudocode (AI ChatGPT generated)
    #
    # Validate query and top_k
    # 
    # tokenize query
    #
    # Extract from index:
    #    number of documents
    #    Average document length
    #    Document lengths
    #    Term frequencies
    #    Document frequencies
    #
    # Initialize empty results list
    #
    # For each document index:
    #
    #     score = 0
    #     for each query term:
    #         Retrieve term frequency for current document
    #         
    #         if term frequency is zero:
    #             continue to next term
    #
    #         Calculate IDF using calculate_idf()
    #         Calculate BM25 numerator
    #         Calculate BM25 denominator
    #         Calculate term contribution
    #         Add contribution to score
    #
    #    Store document index and score in results
    # Sort results by descending score
    # Preserve original document order for ties
    # Return top_k results
    if not isinstance(top_k, int):
        raise TypeError("top_k must be an integer")

    if not isinstance(query, str):
            raise TypeError("The query is not a string")
    
    if top_k < 1:
        raise ValueError("top_k must be positive")

    if not query.strip():
        raise ValueError("Empty query not allowed")

    if not math.isfinite(k1) or k1 < 0:
        raise ValueError("k1 must be finite and nonnegative")

    if not 0 <= b <= 1:
        raise ValueError("b must be between 0 and 1")

    tokens = tokenize(query)

    if not tokens:
        raise ValueError("The query contains no valid tokens")

    number_of_documents = index["number_of_documents"]
    average_document_length = index["average_length_of_document"]
    document_lengths = index["document_lengths"]
    term_frequencies = index["term_frequencies"]
    document_frequencies = index["document_frequencies"]

    if number_of_documents == 0:
        return []
    if average_document_length == 0:
        return [ [i, 0.0] for i in range(min(number_of_documents, top_k))]
    
    list_of_results = []

    for i in range(number_of_documents):
        term_frequency_in_doc = term_frequencies[i]
        document_length = document_lengths[i]
        document_score = 0.0

        for token in tokens:
            frequency = term_frequency_in_doc.get(token, 0)

            if frequency == 0:
                continue

            IDF_of_token = calculate_idf(token, document_frequencies, number_of_documents)

            BM25_numerator = frequency * (k1 + 1)

            BM25_denominator = frequency + k1*(1 - b + b* (document_length / average_document_length))

            contribution = IDF_of_token * (BM25_numerator / BM25_denominator)

            document_score += contribution

        list_of_results.append([i,document_score])

    list_of_results.sort(key=lambda result: result[1], reverse=True)

    first_top_k_result = list_of_results[:top_k]

    return first_top_k_result


# AI-generated integration helper.
def ranked(records: list[dict], scores, top_k: int) -> list[dict]:
    """
    Rank records by descending score and attach ranking metadata.
    Documents with identical scores retain their original order.
    """
    if top_k < 1:
        raise ValueError("top_k must be positive")

    if len(records) != len(scores):
        raise ValueError("Each record must have a corresponding score")

    document_positions = list(range(len(records)))

    document_positions.sort(
        key=lambda i: scores[i], reverse=True
    )

    results = []

    for rank, i in enumerate(document_positions[:top_k], start=1):
        record = records[i].copy()
        record["rank"] = rank
        record["score"] = float(scores[i])

        results.append(record)

    return results

# AI-generated metadata integration helper.
def attach_metadata(records: list[dict], results: list) -> list[dict]:
    """
    Attach original dataset metadata to ranked BM25 results.
    """
    ranked_results = []

    for rank, (position, score) in enumerate(results, start=1):
        record = records[position].copy()
        record["rank"] = rank
        record["score"] = float(score)

        ranked_results.append(record)

    return ranked_results

